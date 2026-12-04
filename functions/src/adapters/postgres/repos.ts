/**
 * The Postgres adapter (ADR-018; S50): every repository port over Drizzle, held to the same
 * storage contract as the in-memory doubles (S46, `repos.contract.test.ts` here, on PGlite).
 * It takes any Drizzle Postgres database: tests hand it PGlite; the Worker will hand it a
 * driver over the `HYPERDRIVE` binding (`wrangler.jsonc`) when S51 composes the app on it.
 *
 * Every versioned write is one statement: insert, or on a key conflict update only when the
 * incoming version is newer (`WHERE excluded.version > <table>.version`), the `applyIfNewer`
 * rule (ADR-022) applied by the database, so a stale or duplicate write changes nothing even
 * when two writers race. JSONB documents come back as fresh objects, so nothing a caller
 * holds aliases the store.
 */
import type { ClipViewEvent } from "@bt/domain/clip-views";
import type { ExtrasHeld, ExtrasRepairState } from "@bt/domain/extras-repair";
import type {
	GameStateFields, GameStateRow, GameStateSource, StoredScheduleDay,
} from "@bt/domain/game-state";
import type { GameRecheckCandidate } from "@bt/domain/past-finished";
import type { PatreonSnapshotMember, PatreonSnapshotRow } from "@bt/domain/patreon-snapshot";
import type { PitchTypeCounts, PlayerGamePitchTypeFacts } from "@bt/domain/pitch-type-facts";
import type { PlayerGameFacts } from "@bt/domain/player-facts";
import type { ScheduleDayTally } from "@bt/domain/schedule-month";
import type { ScheduleMonthCheck } from "@bt/domain/schedule-refresh";
import type { AccountSettings } from "@bt/domain/settings";
import type { GameProjection } from "@bt/domain/store";
import type {
	Entitlements, GameSnapshot, PatronTier, Role, UserProfile,
} from "@bt/domain/types";
import { PG_INTEGER_MAX, PG_INTEGER_MIN } from "@bt/domain/api-routes";
import { addDays } from "@bt/domain/calendar-date";
import { entitlementsForTier } from "@bt/domain/entitlements";
import { LATE_ASKS_CLAIM_LEASE_MS } from "@bt/domain/extras-repair";
import { GAME_RECHECK_CLAIM_LEASE_MS } from "@bt/domain/past-finished";
import { PERCENTILE_METRICS, TEAM_GAME_STATUS_CODES } from "@bt/domain/percentiles";
import {
	PITCH_TYPE_COUNT_FIELDS, PITCH_TYPE_PASS_MAX_DATES, PITCH_TYPE_RETENTION_MAX_ROWS,
} from "@bt/domain/pitch-type-facts";
import { factsGameType } from "@bt/domain/player-facts";
import { PERSON_ID_MAX } from "@bt/domain/player-links";
import {
	dayRegularSeason, dayRegularSeasonTeamIds, distinctTeamIds, storedGameType,
} from "@bt/domain/schedule-month";
import { SCHEDULE_MONTH_CLAIM_LEASE_MS, SCHEDULE_MONTH_REFRESH_INTERVAL_MS } from "@bt/domain/schedule-refresh";
import type {
	ClipEngagementRepository,
	ClipEngagementRow,
	DeletionLog,
	DeletionLogEntry,
	ExtrasRepairCursor,
	ExtrasRepairRepository,
	GameProjectionRepository,
	GameRepository,
	GameStateRepository,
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
	PlayerFactsDueQuery,
	PlayerFactsGameRecord,
	PlayerFactsGateReading,
	PlayerFactsRepository,
	PlayerFactsSweep,
	PlayerFactsWrite,
	PlayerIdRepository,
	PlayerIdRow,
	PlayerPercentileCheckReading,
	PlayerPercentileRankResult,
	PlayerPercentileRankWrite,
	PlayerPercentileRepository,
	PlayerPercentileRow,
	PlayerPercentileState,
	RegisterFileState,
	RegisterFileWrite,
	ReplayArtifact,
	ReplayArtifactRepository,
	ScheduleRepository,
	SettingsRepository,
	UserDataExport,
	UserRepository,
	VenueField,
	VenueFieldRepository,
} from "@bt/ports";
import {
	and, asc, between, eq, inArray, lt, sql,
} from "drizzle-orm";
import type { SQL } from "drizzle-orm";
import type { PgDatabase, PgQueryResultHKT } from "drizzle-orm/pg-core";
import {
	accountSettings, clipEngagement, deletionLog, entitlements, extrasRepair, gameProjections, gameRechecks, games, gameStates, identityLinks, owedEdgePurges,
	patreonMembers, patreonSnapshot, playerIds,
	playerPercentileRankings, playerPercentiles, playerRegisterFiles,
	replayArtifacts,
	scheduleDays, scheduleMonths, tierOverrides, users, venueFields,
} from "./schema.js";

/** Any Drizzle Postgres database: PGlite in tests, node-postgres behind Hyperdrive in the Worker (S51). */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- the schema type parameter differs per driver; the adapter only uses table objects
export type PostgresDb = PgDatabase<PgQueryResultHKT, any>;

/**
 * Writes a game snapshot if it is newer than the stored one; returns how many rows changed
 * (0 for a stale or duplicate write). The repository's `upsert`, exposed so a test can see
 * the database refuse a stale write (S50 AC 2).
 */
export async function upsertGame(db: PostgresDb, game: GameSnapshot): Promise<number>
{
	const changed = await db.insert(games).values({
		gamePk: game.gamePk,
		officialDate: game.officialDate,
		version: game.version,
		document: game,
	}).onConflictDoUpdate({
		target: games.gamePk,
		set: {
			officialDate: sql`excluded.official_date`,
			version: sql`excluded.version`,
			document: sql`excluded.document`,
		},
		setWhere: sql`excluded.version > ${games.version}`,
	}).returning({
		gamePk: games.gamePk,
	});
	return changed.length;
}

/**
 * How much a schedule day's `served_base` rises when an `INSERT … ON CONFLICT (date) DO UPDATE` replaces it (S150 AC 6):
 * the `game_states` versions, read in that statement, of the games the stored document lists and the incoming one
 * (`excluded`) doesn't, so the served version (the day's version plus `served_base` plus its games' state versions)
 * never falls when a game is dropped, and no state write between a read and this write can make it. The one
 * expression for it: the schedule repository's upsert and the baseball-data copy (`baseball-copy.ts`) both use it.
 */
export function servedBaseRaise(): SQL
{
	return sql`COALESCE((SELECT sum(s.version) FROM game_states s
		WHERE s.game_pk IN (SELECT (g->>'gamePk')::integer FROM jsonb_array_elements(schedule_days.document->'games') g)
		AND s.game_pk NOT IN (SELECT (g->>'gamePk')::integer FROM jsonb_array_elements(excluded.document->'games') g)), 0)`;
}

export class PostgresScheduleRepository implements ScheduleRepository
{
	constructor(private readonly db: PostgresDb) {}

	async getByDate(date: string): Promise<StoredScheduleDay | null>
	{
		return (await this.getWithServedBase(date))?.day ?? null;
	}

	async getWithServedBase(date: string): Promise<{ day: StoredScheduleDay;
		servedBase: number; } | null>
	{
		const [row] = await this.db.select({
			document: scheduleDays.document,
			servedBase: scheduleDays.servedBase,
		}).from(scheduleDays).where(eq(scheduleDays.date, date));
		return row ? {
			day: row.document,
			servedBase: Number(row.servedBase),
		} : null;
	}

	/**
	 * One statement: the version-guarded write and the `served_base` raise (`servedBaseRaise`, the dropped games' state
	 * versions read in this same statement) land together or not at all (S150 AC 6). A new day drops nothing. S216: the
	 * statement returns the `served_base` it left (`RETURNING`), and no row when the version guard refused it, so the
	 * caller answers from the day it formed with no read-back.
	 */
	async upsert(day: StoredScheduleDay): Promise<number | null>
	{
		const [stored] = await this.db.insert(scheduleDays).values({
			date: day.date,
			version: day.version,
			document: day,
		}).onConflictDoUpdate({
			target: scheduleDays.date,
			set: {
				version: sql`excluded.version`,
				servedBase: sql`${scheduleDays.servedBase} + ${servedBaseRaise()}`,
				document: sql`excluded.document`,
			},
			setWhere: sql`excluded.version > ${scheduleDays.version}`,
		}).returning({
			servedBase: scheduleDays.servedBase,
		});
		return stored ? Number(stored.servedBase) : null;
	}

	/**
	 * One query for the whole range, unpacking each stored document's games once (S191; a database
	 * review measured 34.8 ms against 22.2 ms for a year when each field unpacked it again): one
	 * `{ gameType, teamIds }` per game, in stored order, over `jsonb_array_elements`, plus the two
	 * stamps, so no document leaves the database. The game count, the teams (S136) and the types
	 * (S167) are then read from that list here, exactly as the memory adapter reads its stored days.
	 * The values arrive as stored: the driver parses the jsonb, so a number arrives as a JS number
	 * and a `null` or string ID as itself, and `distinctTeamIds` (shared with the memory adapter) is
	 * the one guard that drops any non-integer ID, de-duplicates and sorts. `->'gameType'` gives SQL
	 * `NULL` for a game without one, which `jsonb_build_object` keeps as a JSON `null` (a
	 * `jsonb_path_query_array` over `$.games[*].gameType` would drop it and turn a spring day with
	 * an untyped game into a typed one). `dayRegularSeason` and `dayRegularSeasonTeamIds`, shared
	 * too, turn the list into the day's answers.
	 */
	async listGameCounts(from: string, to: string): Promise<ScheduleDayTally[]>
	{
		const rows = await this.db.select({
			date: scheduleDays.date,
			games: sql<{ gameType: unknown;
				teamIds: unknown[]; }[]>`coalesce((select jsonb_agg(jsonb_build_object('gameType', game->'gameType', 'teamIds', jsonb_path_query_array(game, '$.teams.*.id')) order by ord) from jsonb_array_elements(${scheduleDays.document}->'games') with ordinality as g(game, ord)), '[]'::jsonb)`,
			fetchedAt: sql<string>`${scheduleDays.document}->>'fetchedAt'`,
			lastChangedAt: sql<string>`${scheduleDays.document}->>'lastChangedAt'`,
		}).from(scheduleDays).where(between(scheduleDays.date, from, to)).orderBy(asc(scheduleDays.date));
		return rows.map(({ games, ...row }) =>
		{
			// A stored type that isn't a string (hand-edited or older row) counts as no type (`storedGameType`).
			const gameTypes = games.map((game) => storedGameType(game.gameType));
			return {
				...row,
				gameCount: games.length,
				teamIds: distinctTeamIds(games.flatMap((game) => game.teamIds)),
				gameTypes,
				regularSeason: dayRegularSeason(gameTypes),
				regularSeasonTeamIds: dayRegularSeasonTeamIds(games),
			};
		});
	}

	/** One read of the months' records (S194), in month order. */
	async listScheduleMonthChecks(from: string, to: string): Promise<ScheduleMonthCheck[]>
	{
		return this.db.select({
			month: scheduleMonths.month,
			checkedAt: scheduleMonths.checkedAt,
			claimedAt: scheduleMonths.claimedAt,
		}).from(scheduleMonths).where(between(scheduleMonths.month, from, to)).orderBy(asc(scheduleMonths.month));
	}

	/**
	 * One statement: insert the month's record, or move its `checked_at` forward only, so the database
	 * keeps the later of two racing checks whatever order they land in (S194 AC 1).
	 */
	async recordScheduleMonthCheck(month: string, checkedAt: string): Promise<void>
	{
		await this.db.insert(scheduleMonths).values({
			month,
			checkedAt,
		}).onConflictDoUpdate({
			target: scheduleMonths.month,
			set: {
				checkedAt: sql`excluded.checked_at`,
			},
			setWhere: sql`${scheduleMonths.checkedAt} IS NULL OR excluded.checked_at::timestamptz > ${scheduleMonths.checkedAt}::timestamptz`,
		});
	}

	/**
	 * One conditional statement (S194 AC 1): insert the month claimed, or take an existing record's
	 * claim only when the month is still due (no `checked_at`, or one at least
	 * `SCHEDULE_MONTH_REFRESH_INTERVAL_MS` before `at`) and it has no claim or one at least
	 * `SCHEDULE_MONTH_CLAIM_LEASE_MS` older than `at`. A returned row means this caller holds the
	 * claim; two racing claimants can't both get one, since the second's update re-checks the first's
	 * committed claim, and a month another tick checked after this one's read is refused.
	 */
	async claimScheduleMonth(month: string, at: string): Promise<boolean>
	{
		const cutoff = new Date(Date.parse(at) - SCHEDULE_MONTH_CLAIM_LEASE_MS).toISOString();
		const dueBy = new Date(Date.parse(at) - SCHEDULE_MONTH_REFRESH_INTERVAL_MS).toISOString();
		const claimed = await this.db.insert(scheduleMonths).values({
			month,
			claimedAt: at,
		}).onConflictDoUpdate({
			target: scheduleMonths.month,
			set: {
				claimedAt: sql`excluded.claimed_at`,
			},
			setWhere: sql`(${scheduleMonths.claimedAt} IS NULL OR ${scheduleMonths.claimedAt}::timestamptz <= ${cutoff}::timestamptz)
				AND (${scheduleMonths.checkedAt} IS NULL OR ${scheduleMonths.checkedAt}::timestamptz <= ${dueBy}::timestamptz)`,
		}).returning({
			month: scheduleMonths.month,
		});
		return claimed.length > 0;
	}

	/** One statement: insert the month held, or move its `claimed_at` forward only (S194 review). */
	async holdScheduleMonth(month: string, claimedAt: string): Promise<void>
	{
		await this.db.insert(scheduleMonths).values({
			month,
			claimedAt,
		}).onConflictDoUpdate({
			target: scheduleMonths.month,
			set: {
				claimedAt: sql`excluded.claimed_at`,
			},
			setWhere: sql`${scheduleMonths.claimedAt} IS NULL OR excluded.claimed_at::timestamptz > ${scheduleMonths.claimedAt}::timestamptz`,
		});
	}

	/**
	 * One statement for every game asked for (S212 review), over the primary key's range, so only the range's days are
	 * scanned and each document's games are unpacked once (`jsonb_array_elements`), whatever the number of games.
	 */
	async listGameListings(gamePks: readonly number[], from: string, to: string): Promise<{ date: string;
		gamePk: number; }[]>
	{
		if (gamePks.length === 0) return [];
		const result = await this.db.execute(sql`SELECT DISTINCT d.date, (g->>'gamePk')::integer AS game_pk
			FROM ${scheduleDays} d, jsonb_array_elements(d.document->'games') g
			WHERE d.date BETWEEN ${from} AND ${to}
			AND (g->>'gamePk')::integer IN (${sql.join(gamePks.map((gamePk) => sql`${gamePk}::integer`), sql`, `)})
			ORDER BY d.date, game_pk`) as unknown as { rows: { date: string;
			game_pk: number | string; }[]; };
		return result.rows.map((row) => ({
			date: row.date,
			gamePk: Number(row.game_pk),
		}));
	}
}

/** A `game_states` row as the port hands it over. */
function gameStateRow(row: typeof gameStates.$inferSelect): GameStateRow
{
	return {
		gamePk: row.gamePk,
		source: row.source as GameStateSource,
		feedTime: row.feedTime,
		officialDate: row.officialDate,
		startTime: row.startTime,
		state: row.document,
		// S161: no line (SQL NULL, or the fill's JSON `null` mark, both read as null) is left out, as the other adapters do.
		...row.winProbability !== null && {
			winProbability: row.winProbability,
		},
	};
}

/**
 * `game_states` (S150 AC 3). The write is one statement for the whole batch, the port's rule applied by the database:
 * a row whose version is newer replaces the state, the source and the official date; one at the same version is taken
 * only when its document equals the stored one (jsonb `=`: the whole state, its `version` and `lastChangedAt`
 * included) and its feed time is newer (ISO instants, so they compare as text), and then only the accepted feed time
 * and the source move, never the document, so one version never stands for two states (ADR-022). The accepted feed
 * time only moves forward (`GREATEST` ignores a null) and a write with no first pitch keeps the stored one. The line
 * (`win_probability`, S161) moves with the document: a newer version with a line replaces it, a newer one without keeps
 * the stored one (a line never clears), and a same-version write never touches it. JSON `null` there is the fill's mark
 * for a row checked and found without a line (`win-probability-fill.ts`), read as no line. The rows
 * are written in gamePk order, so two batches over the same games lock them in the same order.
 */
export class PostgresGameStateRepository implements GameStateRepository
{
	constructor(private readonly db: PostgresDb) {}

	async getByPk(gamePk: number): Promise<GameStateRow | null>
	{
		const [row] = await this.db.select().from(gameStates).where(eq(gameStates.gamePk, gamePk));
		return row ? gameStateRow(row) : null;
	}

	async getMany(gamePks: readonly number[]): Promise<GameStateRow[]>
	{
		if (gamePks.length === 0) return [];
		return (await this.db.select().from(gameStates).where(inArray(gameStates.gamePk, [...gamePks]))).map(gameStateRow);
	}

	async write(rows: readonly GameStateRow[]): Promise<number[]>
	{
		if (rows.length === 0) return [];
		const newer = sql`excluded.version > ${gameStates.version}`;
		const written = await this.db.insert(gameStates).values([...rows].sort((a, b) => a.gamePk - b.gamePk).map((row) => ({
			gamePk: row.gamePk,
			version: row.state.version,
			source: row.source,
			feedTime: row.feedTime,
			officialDate: row.officialDate,
			startTime: row.startTime,
			document: row.state,
			winProbability: row.winProbability ?? null,
		}))).onConflictDoUpdate({
			target: gameStates.gamePk,
			set: {
				version: sql`excluded.version`,
				source: sql`excluded.source`,
				feedTime: sql`GREATEST(${gameStates.feedTime}, excluded.feed_time)`,
				officialDate: sql`CASE WHEN ${newer} THEN excluded.official_date ELSE ${gameStates.officialDate} END`,
				startTime: sql`COALESCE(excluded.start_time, ${gameStates.startTime})`,
				document: sql`CASE WHEN ${newer} THEN excluded.document ELSE ${gameStates.document} END`,
				// A line never clears: a newer row without one (SQL NULL) keeps the stored line, or the fill's "checked" mark.
				winProbability: sql`CASE WHEN ${newer} THEN COALESCE(excluded.win_probability, ${gameStates.winProbability}) ELSE ${gameStates.winProbability} END`,
			},
			setWhere: sql`${newer}
				OR (excluded.version = ${gameStates.version} AND excluded.document = ${gameStates.document}
					AND excluded.feed_time > COALESCE(${gameStates.feedTime}, ''))`,
		}).returning({
			gamePk: gameStates.gamePk,
		});
		return written.map((row) => row.gamePk);
	}
}

/**
 * `games` (S50), with the re-check records of `game_rechecks` (S212) and the `late_asks_owed_at` mark (S260), each written by
 * its own statement, never by the versioned snapshot writes.
 */
export class PostgresGameRepository implements GameRepository
{
	constructor(private readonly db: PostgresDb) {}

	async getByPk(gamePk: number): Promise<GameSnapshot | null>
	{
		const [row] = await this.db.select({
			document: games.document,
		}).from(games).where(eq(games.gamePk, gamePk));
		return row?.document ?? null;
	}

	/**
	 * One row of a constant or none (S174 AC 4): JSON containment on the keyed row's `highlights`, so the document never
	 * leaves the database. The id goes in as a bound JSON parameter, so quotes or brackets in it are data.
	 */
	async hasHighlight(gamePk: number, mediaId: string): Promise<boolean>
	{
		const rows = await this.db.select({
			found: sql<number>`1`,
		}).from(games).where(and(eq(games.gamePk, gamePk), sql`${games.document}->'highlights' @> ${JSON.stringify([{
			id: mediaId,
		}])}::jsonb`)).limit(1);
		return rows.length > 0;
	}

	async upsert(game: GameSnapshot): Promise<void>
	{
		await upsertGame(this.db, game);
	}

	/** One statement over the primary key (S216 AC 2): a day's games in one read. */
	async getMany(gamePks: readonly number[]): Promise<GameSnapshot[]>
	{
		if (gamePks.length === 0) return [];
		const rows = await this.db.select({
			document: games.document,
		}).from(games).where(inArray(games.gamePk, [...new Set(gamePks)]));
		return rows.map((row) => row.document);
	}

	/**
	 * One statement for the whole batch (S216 AC 2), `upsertGame`'s version guard applied per row by the database; the
	 * rows it took come back (`RETURNING`), so a row a newer stored version refused is left out. Written in gamePk order,
	 * one row per gamePk (its newest version: one statement can't write a row twice), so two batches over the same games
	 * lock them in the same order.
	 */
	async upsertMany(batch: readonly GameSnapshot[]): Promise<number[]>
	{
		const rows = newestByKey(batch, (game) => game.gamePk, (game) => game.version);
		if (rows.length === 0) return [];
		const taken = await this.db.insert(games).values(rows.map((game) => ({
			gamePk: game.gamePk,
			officialDate: game.officialDate,
			version: game.version,
			document: game,
		}))).onConflictDoUpdate({
			target: games.gamePk,
			set: {
				officialDate: sql`excluded.official_date`,
				version: sql`excluded.version`,
				document: sql`excluded.document`,
			},
			setWhere: sql`excluded.version > ${games.version}`,
		}).returning({
			gamePk: games.gamePk,
		});
		return taken.map((row) => row.gamePk);
	}

	/**
	 * Each document is read once (`jsonb_to_record`), not once per field, and only its status, linescore, live moment
	 * and last at-bat's matchup leave the database.
	 */
	async getStateFields(gamePks: readonly number[]): Promise<GameStateFields[]>
	{
		if (gamePks.length === 0) return [];
		const rows = await this.db.select({
			gamePk: games.gamePk,
			fields: sql<Omit<GameStateFields, "gamePk" | "plays"> & { matchup: GameStateFields["plays"][number]["matchup"] | null }>`(SELECT jsonb_build_object(
				'status', d.status, 'linescore', d.linescore, 'live', d.live, 'matchup', d.plays->-1->'matchup')
				FROM jsonb_to_record(${games.document}) AS d(status jsonb, linescore jsonb, live jsonb, plays jsonb))`,
		}).from(games).where(inArray(games.gamePk, [...gamePks])).orderBy(asc(games.gamePk));
		return rows.map(({ gamePk, fields }) => ({
			gamePk,
			status: fields.status,
			linescore: fields.linescore ?? null,
			live: fields.live ?? null,
			plays: fields.matchup ? [{
				matchup: fields.matchup,
			}] : [],
		}));
	}

	async listByDate(date: string): Promise<GameSnapshot[]>
	{
		const rows = await this.db.select({
			document: games.document,
		}).from(games).where(eq(games.officialDate, date)).orderBy(asc(games.gamePk));
		return rows.map((row) => row.document);
	}

	/**
	 * One statement (S212 AC 5): each game of the dates (by the indexed `official_date`), its `windowMode`, first pitch and
	 * suspension time (what `clockWindowMode` judges its window by), and its
	 * served status (the `game_states` row's, else the snapshot's) taken out of the documents, and its `game_rechecks`
	 * record, so a tick with no due game costs this one read.
	 */
	async listRecheckCandidates(from: string, to: string): Promise<GameRecheckCandidate[]>
	{
		const rows = await this.db.select({
			gamePk: games.gamePk,
			officialDate: games.officialDate,
			windowMode: sql<GameSnapshot["windowMode"]>`${games.document}->>'windowMode'`,
			startTime: sql<string | null>`${games.document}->>'startTime'`,
			suspendedAt: sql<string | null>`${games.document}->>'suspendedAt'`,
			status: sql<GameRecheckCandidate["status"]>`COALESCE(${gameStates.document}->'status', ${games.document}->'status')`,
			checkedAt: gameRechecks.checkedAt,
			claimedAt: gameRechecks.claimedAt,
		}).from(games)
			.leftJoin(gameStates, eq(gameStates.gamePk, games.gamePk))
			.leftJoin(gameRechecks, eq(gameRechecks.gamePk, games.gamePk))
			.where(between(games.officialDate, from, to))
			.orderBy(asc(games.gamePk));
		return rows.map((row) => ({
			gamePk: row.gamePk,
			officialDate: row.officialDate,
			windowMode: row.windowMode,
			startTime: row.startTime ?? null,
			suspendedAt: row.suspendedAt ?? null,
			status: {
				codedGameState: row.status.codedGameState,
				detailedState: row.status.detailedState,
			},
			checkedAt: row.checkedAt ?? null,
			claimedAt: row.claimedAt ?? null,
		}));
	}

	/**
	 * One conditional statement (S212 AC 5), as `claimScheduleMonth`: insert the game claimed, or take an existing
	 * record's claim only when the game is still due (no `checked_at`, or one at least
	 * `SCHEDULE_MONTH_REFRESH_INTERVAL_MS` before `at`) and has no claim or one at least `GAME_RECHECK_CLAIM_LEASE_MS`
	 * older than `at`; a returned row means this caller holds the claim.
	 */
	async claimGameRecheck(gamePk: number, at: string): Promise<boolean>
	{
		const cutoff = new Date(Date.parse(at) - GAME_RECHECK_CLAIM_LEASE_MS).toISOString();
		const dueBy = new Date(Date.parse(at) - SCHEDULE_MONTH_REFRESH_INTERVAL_MS).toISOString();
		const claimed = await this.db.insert(gameRechecks).values({
			gamePk,
			claimedAt: at,
		}).onConflictDoUpdate({
			target: gameRechecks.gamePk,
			set: {
				claimedAt: sql`excluded.claimed_at`,
			},
			setWhere: sql`(${gameRechecks.claimedAt} IS NULL OR ${gameRechecks.claimedAt}::timestamptz <= ${cutoff}::timestamptz)
				AND (${gameRechecks.checkedAt} IS NULL OR ${gameRechecks.checkedAt}::timestamptz <= ${dueBy}::timestamptz)`,
		}).returning({
			gamePk: gameRechecks.gamePk,
		});
		return claimed.length > 0;
	}

	/** One statement: insert the game's record, or move its `checked_at` forward only (S212 AC 5). */
	async recordGameRecheck(gamePk: number, checkedAt: string): Promise<void>
	{
		await this.db.insert(gameRechecks).values({
			gamePk,
			checkedAt,
		}).onConflictDoUpdate({
			target: gameRechecks.gamePk,
			set: {
				checkedAt: sql`excluded.checked_at`,
			},
			setWhere: sql`${gameRechecks.checkedAt} IS NULL OR excluded.checked_at::timestamptz > ${gameRechecks.checkedAt}::timestamptz`,
		});
	}

	/** One statement: insert the game held, or move its `claimed_at` forward only (as `holdScheduleMonth`). */
	async holdGameRecheck(gamePk: number, claimedAt: string): Promise<void>
	{
		await this.db.insert(gameRechecks).values({
			gamePk,
			claimedAt,
		}).onConflictDoUpdate({
			target: gameRechecks.gamePk,
			set: {
				claimedAt: sql`excluded.claimed_at`,
			},
			setWhere: sql`${gameRechecks.claimedAt} IS NULL OR excluded.claimed_at::timestamptz > ${gameRechecks.claimedAt}::timestamptz`,
		});
	}

	/** One statement over the keys (S260 AC 2): sets `late_asks_owed_at` alone, never `version` or `document`. */
	async markLateAsksOwed(gamePks: readonly number[], at: string): Promise<void>
	{
		if (gamePks.length === 0) return;
		await this.db.update(games).set({
			lateAsksOwedAt: at,
		}).where(inArray(games.gamePk, [...new Set(gamePks)]));
	}

	/** One statement over the keys (S260 AC 2): clears `late_asks_owed_at` of the ones still marked at `at` alone. */
	async clearLateAsksOwed(gamePks: readonly number[], at: string): Promise<void>
	{
		if (gamePks.length === 0) return;
		await this.db.update(games).set({
			lateAsksOwedAt: null,
		}).where(and(inArray(games.gamePk, [...new Set(gamePks)]), eq(games.lateAsksOwedAt, at)));
	}

	/**
	 * One statement (S260 AC 2): the oldest marked row at least `LATE_ASKS_CLAIM_LEASE_MS` old, found on the partial index
	 * `games_late_asks_owed` (text order is time order: every mark is a `toISOString`), locked with `SKIP LOCKED` so a racing
	 * caller passes over it, and its mark moved to `at` so it isn't claimed again before the lease runs out.
	 */
	async claimLateAsksOwed(at: string): Promise<number | null>
	{
		const result = await this.db.execute(lateAsksClaim(at)) as unknown as { rows: { game_pk: number | string }[] };
		const row = result.rows[0];
		return row ? Number(row.game_pk) : null;
	}
}

/**
 * The marked-game lookup's statement (S260 AC 2), exported so its test can `EXPLAIN` it: claims the oldest mark at least
 * `LATE_ASKS_CLAIM_LEASE_MS` older than `at`.
 */
export function lateAsksClaim(at: string): SQL
{
	const cutoff = new Date(Date.parse(at) - LATE_ASKS_CLAIM_LEASE_MS).toISOString();
	return sql`UPDATE games SET late_asks_owed_at = ${at}
		WHERE game_pk = (SELECT game_pk FROM games WHERE late_asks_owed_at IS NOT NULL AND late_asks_owed_at <= ${cutoff}
			ORDER BY late_asks_owed_at LIMIT 1 FOR UPDATE SKIP LOCKED)
		RETURNING game_pk`;
}

/** One row of the extras repair scan (S260 AC 4): the cursor's columns beside one game's, which are null past the last game. */
type ExtrasRepairScanRow = {
	before_date: string | null;
	before_game_pk: number | string | null;
	state: ExtrasRepairState;
	game_pk: number | string | null;
	official_date: string | null;
	coded: string | null;
	uniforms: boolean | null;
	rule_settings: boolean | null;
	pick_media: boolean | null;
	pick_fan: boolean | null;
	play_metrics: boolean | null;
};

/**
 * The extras repair scan (S260 AC 4), one statement, exported so its test can `EXPLAIN` it: a data-modifying CTE claims the
 * cursor row (made by the first tick: `INSERT … ON CONFLICT DO UPDATE … WHERE`, taken only while the walk hasn't ended and
 * no lease holds at `now`), and a lateral read of the games before it, newest first, over the `games_official_date` index
 * (its condition bounds the date first, so the index scan starts at the cursor's day), returns each game's key, date,
 * served status (its `game_states` row's, else its snapshot's, as the re-check's read takes it) and which extras it holds,
 * never the document. The `limit` games are picked first, their documents carried unread (a stored document is a
 * pointer to its compressed value until something looks inside), and only then is each picked game's document read,
 * once, through `jsonb_each` (S260 review: Postgres keeps no decompressed copy, so each `document` mention read it again,
 * six times a row, and for every game of the days the index read, not only the `limit` it returned). No rows at all: the
 * walk is done or held; one row with a null game:
 * no game is left before the cursor.
 */
export function extrasRepairScan(now: string, until: string, cutoff: string, limit: number): SQL
{
	return sql`WITH claim AS (
		INSERT INTO extras_repair (id, lease_until) VALUES (1, ${until})
		ON CONFLICT (id) DO UPDATE SET lease_until = excluded.lease_until
		WHERE NOT extras_repair.done AND (extras_repair.lease_until IS NULL OR extras_repair.lease_until <= ${now})
		RETURNING before_date, before_game_pk, state
	)
	SELECT c.before_date, c.before_game_pk, c.state, g.game_pk, g.official_date, g.coded, g.uniforms, g.rule_settings, g.pick_media, g.pick_fan, g.play_metrics
	FROM claim c LEFT JOIN LATERAL (
		SELECT k.game_pk, k.official_date, COALESCE(s.document->'status'->>'codedGameState', x.coded) AS coded,
			x.uniforms, x.rule_settings, x.pick_media, x.pick_fan, x.play_metrics
		FROM (
			SELECT game_pk, official_date, document FROM games
			WHERE official_date <= COALESCE(c.before_date, ${cutoff})
				AND (c.before_date IS NULL OR official_date < c.before_date OR game_pk < c.before_game_pk)
			ORDER BY official_date DESC, game_pk DESC
			LIMIT ${limit}
		) k
		LEFT JOIN game_states s ON s.game_pk = k.game_pk
		CROSS JOIN LATERAL (
			SELECT COALESCE(bool_or(e.key = 'uniforms'), false) AS uniforms, COALESCE(bool_or(e.key = 'ruleSettings'), false) AS rule_settings,
				COALESCE(bool_or(e.key = 'playerOfTheGame' AND e.value ? 'media'), false) AS pick_media,
				COALESCE(bool_or(e.key = 'playerOfTheGame' AND e.value ? 'fan'), false) AS pick_fan,
				COALESCE(bool_or(e.key = 'playMetrics'), false) AS play_metrics,
				max(e.value->>'codedGameState') FILTER (WHERE e.key = 'status') AS coded
			FROM jsonb_each(k.document) e
		) x
	) g ON true
	ORDER BY g.official_date DESC, g.game_pk DESC`;
}

/** `extras_repair` (S260 AC 4): the walk's cursor, two statements a tick. */
export class PostgresExtrasRepairRepository implements ExtrasRepairRepository
{
	constructor(private readonly db: PostgresDb) {}

	async claimAndScan(now: string, until: string, cutoff: string, limit: number): Promise<{ cursor: ExtrasRepairCursor;
		games: ExtrasHeld[]; } | null>
	{
		const { rows } = await this.db.execute(extrasRepairScan(now, until, cutoff, limit)) as unknown as { rows: ExtrasRepairScanRow[] };
		const first = rows[0];
		if (!first) return null;
		return {
			cursor: {
				beforeDate: first.before_date,
				beforeGamePk: first.before_game_pk === null ? null : Number(first.before_game_pk),
				state: first.state,
			},
			games: rows.filter((row) => row.game_pk !== null).map((row) => ({
				gamePk: Number(row.game_pk),
				officialDate: row.official_date!,
				codedGameState: row.coded ?? "",
				uniforms: row.uniforms === true,
				ruleSettings: row.rule_settings === true,
				pickMedia: row.pick_media === true,
				pickFan: row.pick_fan === true,
				playMetrics: row.play_metrics === true,
			})),
		};
	}

	async move(until: string, cursor: ExtrasRepairCursor, done: boolean): Promise<boolean>
	{
		const moved = await this.db.update(extrasRepair).set({
			beforeDate: cursor.beforeDate,
			beforeGamePk: cursor.beforeGamePk,
			state: cursor.state,
			done,
			leaseUntil: null,
		}).where(and(eq(extrasRepair.id, 1), eq(extrasRepair.leaseUntil, until))).returning({
			id: extrasRepair.id,
		});
		return moved.length > 0;
	}
}

/**
 * The `retry_at` of every path-only owed purge (S219): a time no `retry_at::timestamptz <= now` ever reaches, so a Worker
 * from before S161, which lists owed purges by `retry_at` alone and sends each URL as it is, never lists a path the edge
 * would refuse (refusing the whole batch, and so deferring the full URLs listed beside it). The row's real retry time is
 * in `path_retry_at`.
 */
export const OWED_PATH_HIDDEN_RETRY_AT = "infinity";

/**
 * `owed_edge_purges` (S212): each write is one statement. An owe inserts the URLs or re-owes them (a new version from
 * the table's sequence, never reused, failures and retry time cleared); a settle or a deferral touches a row only while its version is the listed one, so a
 * URL owed again after the cron listed it is never dropped by that listing's settle.
 *
 * Older Workers share this table (S219): after a rollback to a release from before S161, or between the deploy's
 * migrate step and its Worker, a Worker that knows only full URLs reads it. So a path-only owe (`/api/v1/…`, owed by
 * S161's win-probability fill, which has no origin) keeps {@link OWED_PATH_HIDDEN_RETRY_AT} in `retry_at`, the column
 * such a Worker lists by, and its real retry time in `path_retry_at`; a full URL keeps its retry time in `retry_at`
 * exactly as before, so every release reads full URLs the same way. A Worker from S161 up to S219 doesn't list path
 * rows either; they wait for this one, which clears them on its next tick.
 */
export class PostgresOwedEdgePurgeRepository implements OwedEdgePurgeRepository
{
	constructor(private readonly db: PostgresDb) {}

	async owe(urls: readonly string[], at: string): Promise<void>
	{
		const unique = [...new Set(urls)];
		if (unique.length === 0) return;
		// A new row takes its version from the column's default, the sequence; a re-owe takes the next one too.
		await this.db.insert(owedEdgePurges).values(unique.map((url) => ({
			url,
			owedAt: at,
			retryAt: url.startsWith("/") ? OWED_PATH_HIDDEN_RETRY_AT : null,
		}))).onConflictDoUpdate({
			target: owedEdgePurges.url,
			set: {
				owedAt: sql`excluded.owed_at`,
				version: sql`nextval('owed_edge_purges_version_seq')`,
				failures: 0,
				retryAt: sql`excluded.retry_at`,
				pathRetryAt: null,
			},
		});
	}

	/**
	 * The owes due at `at`, oldest owed first: a full URL by its `retry_at`, a path-only one by its `path_retry_at`, since
	 * its `retry_at` is {@link OWED_PATH_HIDDEN_RETRY_AT} (S219). An older Worker's listing, `retry_at` alone, never
	 * reaches the path-only rows, so it never sends one as it is.
	 */
	async listDue(at: string, limit: number): Promise<OwedEdgePurge[]>
	{
		return this.db.select({
			url: owedEdgePurges.url,
			owedAt: owedEdgePurges.owedAt,
			version: owedEdgePurges.version,
			failures: owedEdgePurges.failures,
		}).from(owedEdgePurges)
			.where(sql`CASE WHEN starts_with(${owedEdgePurges.url}, '/')
				THEN ${owedEdgePurges.pathRetryAt} IS NULL OR ${owedEdgePurges.pathRetryAt}::timestamptz <= ${at}::timestamptz
				ELSE ${owedEdgePurges.retryAt} IS NULL OR ${owedEdgePurges.retryAt}::timestamptz <= ${at}::timestamptz END`)
			.orderBy(sql`${owedEdgePurges.owedAt}::timestamptz`, asc(owedEdgePurges.url))
			.limit(limit);
	}

	async settle(purges: readonly Pick<OwedEdgePurge, "url" | "version">[]): Promise<void>
	{
		if (purges.length === 0) return;
		await this.db.delete(owedEdgePurges).where(listedVersions(purges));
	}

	/** Defers each listed purge to `retryAt`: a path-only one in `path_retry_at`, its `retry_at` left hidden (S219). */
	async defer(purges: readonly Pick<OwedEdgePurge, "url" | "version">[], retryAt: string): Promise<void>
	{
		if (purges.length === 0) return;
		await this.db.update(owedEdgePurges).set({
			failures: sql`${owedEdgePurges.failures} + 1`,
			retryAt: sql`CASE WHEN starts_with(${owedEdgePurges.url}, '/') THEN ${OWED_PATH_HIDDEN_RETRY_AT}::text ELSE ${retryAt}::text END`,
			pathRetryAt: sql`CASE WHEN starts_with(${owedEdgePurges.url}, '/') THEN ${retryAt}::text ELSE NULL END`,
		}).where(listedVersions(purges));
	}
}

/** The rows of `purges` still at their listed versions: `(url, version) IN (…)`. */
function listedVersions(purges: readonly Pick<OwedEdgePurge, "url" | "version">[]): SQL
{
	return sql`(${owedEdgePurges.url}, ${owedEdgePurges.version}) IN (${sql.join(purges.map((purge) => sql`(${purge.url}, ${purge.version}::bigint)`), sql`, `)})`;
}

export class PostgresGameProjectionRepository implements GameProjectionRepository
{
	constructor(private readonly db: PostgresDb) {}

	async getByPk(gamePk: number): Promise<GameProjection | null>
	{
		const [row] = await this.db.select({
			document: gameProjections.document,
		}).from(gameProjections).where(eq(gameProjections.gamePk, gamePk));
		return row?.document ?? null;
	}

	async upsert(projection: GameProjection): Promise<void>
	{
		await this.db.insert(gameProjections).values({
			gamePk: projection.header.gamePk,
			version: projection.header.version,
			document: projection,
		}).onConflictDoUpdate({
			target: gameProjections.gamePk,
			set: {
				version: sql`excluded.version`,
				document: sql`excluded.document`,
			},
			setWhere: sql`excluded.version > ${gameProjections.version}`,
		});
	}

	/** One statement for the whole batch (S216 AC 2), as {@link PostgresGameRepository.upsertMany}: the rows it took come back. */
	async upsertMany(batch: readonly GameProjection[]): Promise<number[]>
	{
		const rows = newestByKey(batch, (projection) => projection.header.gamePk, (projection) => projection.header.version);
		if (rows.length === 0) return [];
		const taken = await this.db.insert(gameProjections).values(rows.map((projection) => ({
			gamePk: projection.header.gamePk,
			version: projection.header.version,
			document: projection,
		}))).onConflictDoUpdate({
			target: gameProjections.gamePk,
			set: {
				version: sql`excluded.version`,
				document: sql`excluded.document`,
			},
			setWhere: sql`excluded.version > ${gameProjections.version}`,
		}).returning({
			gamePk: gameProjections.gamePk,
		});
		return taken.map((row) => row.gamePk);
	}
}

/** One value per key, the newest by `versionOf`, in key order: what a multi-row upsert writes (S216). */
function newestByKey<T>(values: readonly T[], keyOf: (value: T) => number, versionOf: (value: T) => number): T[]
{
	const newest = new Map<number, T>();
	for (const value of values)
	{
		const held = newest.get(keyOf(value));
		if (held === undefined || versionOf(value) > versionOf(held)) newest.set(keyOf(value), value);
	}
	return [...newest.values()].sort((a, b) => keyOf(a) - keyOf(b));
}

export class PostgresReplayArtifactRepository implements ReplayArtifactRepository
{
	constructor(private readonly db: PostgresDb) {}

	async getByPk(gamePk: number): Promise<ReplayArtifact | null>
	{
		const [row] = await this.db.select({
			document: replayArtifacts.document,
		}).from(replayArtifacts).where(eq(replayArtifacts.gamePk, gamePk));
		return row?.document ?? null;
	}

	async upsert(artifact: ReplayArtifact): Promise<void>
	{
		await this.db.insert(replayArtifacts).values({
			gamePk: artifact.gamePk,
			version: artifact.version,
			document: artifact,
		}).onConflictDoUpdate({
			target: replayArtifacts.gamePk,
			set: {
				version: sql`excluded.version`,
				document: sql`excluded.document`,
			},
			setWhere: sql`excluded.version > ${replayArtifacts.version}`,
		});
	}
}

/**
 * Each venue's field drawing (S105): one row per venue id, replaced only by a later ask (`fetched_at`, ADR-022), and a
 * kept drawing never by a later ask that got none (`VenueFieldRepository.upsert`).
 */
export class PostgresVenueFieldRepository implements VenueFieldRepository
{
	constructor(private readonly db: PostgresDb) {}

	async get(venueId: number): Promise<VenueField | null>
	{
		const [row] = await this.db.select().from(venueFields).where(eq(venueFields.venueId, venueId));
		return row ? {
			venueId: row.venueId,
			svg: row.svg,
			fetchedAt: row.fetchedAt,
		} : null;
	}

	async upsert(field: VenueField): Promise<void>
	{
		await this.db.insert(venueFields).values(field).onConflictDoUpdate({
			target: venueFields.venueId,
			set: {
				svg: sql`excluded.svg`,
				fetchedAt: sql`excluded.fetched_at`,
			},
			setWhere: sql`(${venueFields.svg} IS NULL OR excluded.svg IS NOT NULL)
				AND excluded.fetched_at::timestamptz > ${venueFields.fetchedAt}::timestamptz`,
		});
	}
}

/**
 * The anonymous daily clip counts (S174 AC 3): `record` is one `INSERT … ON CONFLICT … DO UPDATE SET count = count + 1`,
 * so Postgres raises the row's count atomically and two records of one key at once end at 2. Reads order text
 * `COLLATE "C"` (by code unit, as the memory double does), never by the database's locale.
 */
export class PostgresClipEngagementRepository implements ClipEngagementRepository
{
	constructor(private readonly db: PostgresDb) {}

	async record(mediaId: string, gamePk: number, viewDay: string, event: ClipViewEvent, shownPosition: number): Promise<void>
	{
		await this.db.insert(clipEngagement).values({
			mediaId,
			gamePk,
			viewDay,
			event,
			shownPosition,
			count: 1,
		}).onConflictDoUpdate({
			target: [clipEngagement.gamePk, clipEngagement.mediaId, clipEngagement.viewDay, clipEngagement.event, clipEngagement.shownPosition],
			set: {
				count: sql`${clipEngagement.count} + 1`,
			},
		});
	}

	async countsFor(gamePk: number): Promise<ClipEngagementRow[]>
	{
		return this.rowsWhere(eq(clipEngagement.gamePk, gamePk));
	}

	async exportRange(fromDay: string, toDay: string): Promise<ClipEngagementRow[]>
	{
		return this.rowsWhere(between(clipEngagement.viewDay, fromDay, toDay));
	}

	/** The rows `where` picks, in the port's order: day, game, media id, event, shown position. */
	private async rowsWhere(where: SQL | undefined): Promise<ClipEngagementRow[]>
	{
		const rows = await this.db.select().from(clipEngagement).where(where).orderBy(
			sql`${clipEngagement.viewDay} COLLATE "C"`,
			asc(clipEngagement.gamePk),
			sql`${clipEngagement.mediaId} COLLATE "C"`,
			sql`${clipEngagement.event} COLLATE "C"`,
			asc(clipEngagement.shownPosition),
		);
		return rows.map((row) => ({
			mediaId: row.mediaId,
			gamePk: row.gamePk,
			viewDay: row.viewDay,
			event: row.event,
			shownPosition: row.shownPosition,
			count: row.count,
		}));
	}
}

/** The entitlements row for `uid`, as stored. */
function entitlementsRow(uid: string, value: Entitlements)
{
	return {
		uid,
		tier: value.tier,
		fasterLiveRefresh: value.fasterLiveRefresh,
		cloudSyncedSettings: value.cloudSyncedSettings,
		savantLinks: value.savantLinks,
	};
}

/**
 * Users, their entitlements, their identity links (ADR-019) and staging's tier overrides (S215,
 * a table of their own, so an override never writes the real tier). Profiles carry no version:
 * an upsert replaces the profile, as the in-memory double does. A provider account links to
 * one uid; linking it to another throws.
 */
export class PostgresUserRepository implements UserRepository
{
	constructor(private readonly db: PostgresDb) {}

	async getByUid(uid: string): Promise<UserProfile | null>
	{
		const [row] = await this.db.select().from(users).innerJoin(entitlements, eq(entitlements.uid, users.uid)).where(eq(users.uid, uid));
		if (!row) return null;
		const { users: user, entitlements: granted } = row;
		return {
			uid: user.uid,
			email: user.email,
			displayName: user.displayName,
			patreonUserId: user.patreonUserId,
			role: user.role as Role,
			entitlements: {
				tier: granted.tier as PatronTier,
				fasterLiveRefresh: granted.fasterLiveRefresh,
				cloudSyncedSettings: granted.cloudSyncedSettings,
				savantLinks: granted.savantLinks,
				// S209 AC 9: derived from the stored tier, never a column, so a row stored before S209 reads it and a
				// deploy's migrate-before-Worker gap or a rollback can't leave it out of step with the tier.
				statsProviderChoice: entitlementsForTier(granted.tier as PatronTier).statsProviderChoice,
			},
			createdAt: user.createdAt,
			updatedAt: user.updatedAt,
		};
	}

	async upsert(user: UserProfile): Promise<void>
	{
		const profile = {
			uid: user.uid,
			email: user.email,
			displayName: user.displayName,
			patreonUserId: user.patreonUserId,
			role: user.role,
			createdAt: user.createdAt,
			updatedAt: user.updatedAt,
		};
		await this.db.insert(users).values(profile).onConflictDoUpdate({
			target: users.uid,
			set: profile,
		});
		const granted = entitlementsRow(user.uid, user.entitlements);
		await this.db.insert(entitlements).values(granted).onConflictDoUpdate({
			target: entitlements.uid,
			set: granted,
		});
	}

	async setEntitlements(uid: string, value: Entitlements): Promise<void>
	{
		const [existing] = await this.db.select({
			uid: users.uid,
		}).from(users).where(eq(users.uid, uid));
		if (!existing) return;
		const granted = entitlementsRow(uid, value);
		await this.db.insert(entitlements).values(granted).onConflictDoUpdate({
			target: entitlements.uid,
			set: granted,
		});
		await this.db.update(users).set({
			updatedAt: new Date().toISOString(),
		}).where(eq(users.uid, uid));
	}

	async getTierOverride(uid: string): Promise<PatronTier | null>
	{
		const [row] = await this.db.select({
			tier: tierOverrides.tier,
		}).from(tierOverrides).where(eq(tierOverrides.uid, uid));
		return row?.tier ?? null;
	}

	async setTierOverride(uid: string, tier: PatronTier | null): Promise<void>
	{
		if (tier === null)
		{
			await this.db.delete(tierOverrides).where(eq(tierOverrides.uid, uid));
			return;
		}
		// Only for an existing user (the foreign key would refuse anything else), as setEntitlements.
		const [existing] = await this.db.select({
			uid: users.uid,
		}).from(users).where(eq(users.uid, uid));
		if (!existing) return;
		await this.db.insert(tierOverrides).values({
			uid,
			tier,
		}).onConflictDoUpdate({
			target: tierOverrides.uid,
			set: {
				tier,
			},
		});
	}

	async linkIdentity(provider: string, subject: string, uid: string): Promise<void>
	{
		const linked = await this.getByIdentity(provider, subject);
		if (linked !== null && linked !== uid)
		{
			throw new Error(`${provider} account ${subject} is already linked to another user`);
		}
		await this.db.insert(identityLinks).values({
			provider,
			subject,
			uid,
		}).onConflictDoNothing();
	}

	async getByIdentity(provider: string, subject: string): Promise<string | null>
	{
		const [row] = await this.db.select({
			uid: identityLinks.uid,
		}).from(identityLinks).where(and(eq(identityLinks.provider, provider), eq(identityLinks.subject, subject)));
		return row?.uid ?? null;
	}

	async exportFor(uid: string): Promise<UserDataExport | null>
	{
		const profile = await this.getByUid(uid);
		const identities = await this.db.select({
			provider: identityLinks.provider,
			subject: identityLinks.subject,
		}).from(identityLinks).where(eq(identityLinks.uid, uid)).orderBy(asc(identityLinks.provider), asc(identityLinks.subject));
		const tierOverride = await this.getTierOverride(uid);
		return profile === null && identities.length === 0 && tierOverride === null ? null : {
			profile,
			identities,
			...tierOverride !== null && {
				tierOverride,
			},
		};
	}

	async deleteFor(uid: string): Promise<void>
	{
		await this.db.delete(identityLinks).where(eq(identityLinks.uid, uid));
		// The tier override goes too, named here though ON DELETE CASCADE would also take it (S215).
		await this.db.delete(tierOverrides).where(eq(tierOverrides.uid, uid));
		// Entitlements go with the user (ON DELETE CASCADE).
		await this.db.delete(users).where(eq(users.uid, uid));
	}
}

/** Account settings (ADR-027, S6): a newer version replaces the stored document. */
export class PostgresSettingsRepository implements SettingsRepository
{
	constructor(private readonly db: PostgresDb) {}

	async get(uid: string): Promise<AccountSettings | null>
	{
		const [row] = await this.db.select().from(accountSettings).where(eq(accountSettings.uid, uid));
		if (!row) return null;
		return {
			favoriteTeamIds: row.favoriteTeamIds,
			opensFirst: row.opensFirst,
			gameRowSlot: row.gameRowSlot,
			collapseNonFavorites: row.collapseNonFavorites,
			hideScores: row.hideScores,
			videoPlayer: row.videoPlayer,
			statsProvider: row.statsProvider,
			version: row.version,
		};
	}

	async upsert(uid: string, settings: AccountSettings): Promise<void>
	{
		const row = {
			uid,
			favoriteTeamIds: settings.favoriteTeamIds,
			opensFirst: settings.opensFirst,
			gameRowSlot: settings.gameRowSlot,
			collapseNonFavorites: settings.collapseNonFavorites,
			hideScores: settings.hideScores,
			videoPlayer: settings.videoPlayer,
			statsProvider: settings.statsProvider,
			version: settings.version,
		};
		await this.db.insert(accountSettings).values(row).onConflictDoUpdate({
			target: accountSettings.uid,
			set: {
				favoriteTeamIds: sql`excluded.favorite_team_ids`,
				opensFirst: sql`excluded.opens_first`,
				gameRowSlot: sql`excluded.game_row_slot`,
				collapseNonFavorites: sql`excluded.collapse_non_favorites`,
				hideScores: sql`excluded.hide_scores`,
				videoPlayer: sql`excluded.video_player`,
				statsProvider: sql`excluded.stats_provider`,
				version: sql`excluded.version`,
			},
			setWhere: sql`excluded.version > ${accountSettings.version}`,
		});
	}

	async exportFor(uid: string): Promise<AccountSettings | null>
	{
		return this.get(uid);
	}

	async deleteFor(uid: string): Promise<void>
	{
		await this.db.delete(accountSettings).where(eq(accountSettings.uid, uid));
	}
}

/**
 * MLB's players and their outside ids (S209, `PlayerIdRepository`), written only by the cron's register sync: each
 * register file's rows replaced in one statement, and the file's sync state beside them in `player_register_files`.
 * An id past `PERSON_ID_MAX` is never sent to the database (it can't be stored, so it has no row).
 */
export class PostgresPlayerIdRepository implements PlayerIdRepository
{
	constructor(private readonly db: PostgresDb) {}

	async getMany(personIds: readonly number[]): Promise<PlayerIdRow[]>
	{
		const wanted = [...new Set(personIds)].filter((id) => Number.isInteger(id) && id > 0 && id <= PERSON_ID_MAX);
		if (wanted.length === 0) return [];
		return this.db.select({
			personId: playerIds.personId,
			fangraphsId: playerIds.fangraphsId,
			bbrefId: playerIds.bbrefId,
		}).from(playerIds).where(inArray(playerIds.personId, wanted)).orderBy(asc(playerIds.personId));
	}

	async registerFiles(): Promise<RegisterFileState[]>
	{
		return this.db.select().from(playerRegisterFiles);
	}

	/**
	 * One conditional statement, `claimScheduleMonth`'s pattern: insert the file's record claimed, or take an existing
	 * record's claim only while the file is still due (never synced, or last synced before `dueBefore`) and not tried
	 * since `retryBefore`. A returned row means this caller holds it; the second of two racing claims re-checks the
	 * first's committed `tried_at` and is refused.
	 */
	async claimRegisterFile(file: string, at: string, dueBefore: string, retryBefore: string): Promise<boolean>
	{
		const claimed = await this.db.insert(playerRegisterFiles).values({
			file,
			triedAt: at,
		}).onConflictDoUpdate({
			target: playerRegisterFiles.file,
			set: {
				triedAt: sql`excluded.tried_at`,
			},
			setWhere: sql`(${playerRegisterFiles.syncedAt} IS NULL OR ${playerRegisterFiles.syncedAt}::timestamptz < ${dueBefore}::timestamptz)
				AND (${playerRegisterFiles.triedAt} IS NULL OR ${playerRegisterFiles.triedAt}::timestamptz < ${retryBefore}::timestamptz)`,
		}).returning({
			file: playerRegisterFiles.file,
		});
		return claimed.length > 0;
	}

	async markRegisterFileUnchanged(file: string, at: string): Promise<void>
	{
		await this.db.update(playerRegisterFiles).set({
			syncedAt: at,
		}).where(eq(playerRegisterFiles.file, file));
	}

	/**
	 * One statement, so it all lands or none of it does: the file's rows from one JSON parameter, inserted or updated
	 * only where a stored row's ids or file differ (`IS DISTINCT FROM`, so a re-sync of an unchanged row writes
	 * nothing), the rows this file wrote before and no longer has deleted, and the file's ETag and sync time stored.
	 * `xmax = 0` tells an inserted row from an updated one in `RETURNING`.
	 */
	async replaceRegisterFile(file: string, rows: readonly PlayerIdRow[], etag: string | null, at: string): Promise<RegisterFileWrite>
	{
		// One row per person id, the last given (the port's rule): `ON CONFLICT` can't touch one row twice (SQLSTATE 21000).
		const unique = new Map(rows.filter((row) => row.personId > 0 && row.personId <= PERSON_ID_MAX).map((row) => [row.personId, row]));
		const incoming = JSON.stringify([...unique.values()].map((row) => ({
			person_id: row.personId,
			fangraphs_id: row.fangraphsId,
			bbref_id: row.bbrefId,
		})));
		const result = await this.db.execute(sql`WITH incoming AS (
			SELECT * FROM json_to_recordset(${incoming}::json) AS r(person_id integer, fangraphs_id text, bbref_id text)
		), written AS (
			INSERT INTO player_ids (person_id, fangraphs_id, bbref_id, register_file)
			SELECT person_id, fangraphs_id, bbref_id, ${file} FROM incoming
			ON CONFLICT (person_id) DO UPDATE SET fangraphs_id = excluded.fangraphs_id, bbref_id = excluded.bbref_id, register_file = excluded.register_file
			WHERE (player_ids.fangraphs_id, player_ids.bbref_id, player_ids.register_file) IS DISTINCT FROM (excluded.fangraphs_id, excluded.bbref_id, excluded.register_file)
			RETURNING (xmax = 0) AS inserted
		), removed AS (
			-- A row is owned by the last file that wrote it. If two files name one MLB id, the later one owns it, and
			-- when that one drops the id the row goes though the other still holds it, until the other next changes
			-- (it answers 304 meanwhile). The register keys each person to one file, so only a duplicate does this.
			DELETE FROM player_ids p WHERE p.register_file = ${file} AND NOT EXISTS (SELECT 1 FROM incoming i WHERE i.person_id = p.person_id) RETURNING 1
		), state AS (
			INSERT INTO player_register_files (file, etag, synced_at, tried_at) VALUES (${file}, ${etag}, ${at}, ${at})
			ON CONFLICT (file) DO UPDATE SET etag = excluded.etag, synced_at = excluded.synced_at, tried_at = excluded.tried_at RETURNING 1
		)
		SELECT (SELECT count(*) FROM written WHERE inserted)::integer AS inserted, (SELECT count(*) FROM written WHERE NOT inserted)::integer AS updated,
			(SELECT count(*) FROM removed)::integer AS deleted, (SELECT count(*) FROM state)::integer AS state`) as unknown as { rows: RegisterFileWrite[] };
		const [row] = result.rows;
		return {
			inserted: Number(row?.inserted ?? 0),
			updated: Number(row?.updated ?? 0),
			deleted: Number(row?.deleted ?? 0),
		};
	}
}

/** The deletion log (ADR-028): appended once per deletion, read in order for re-applying after a restore. */
export class PostgresDeletionLog implements DeletionLog
{
	constructor(private readonly db: PostgresDb) {}

	async record(entry: DeletionLogEntry): Promise<void>
	{
		await this.db.insert(deletionLog).values({
			uid: entry.uid,
			deletedAt: entry.deletedAt,
		});
	}

	async list(): Promise<DeletionLogEntry[]>
	{
		return this.db.select({
			uid: deletionLog.uid,
			deletedAt: deletionLog.deletedAt,
		}).from(deletionLog).orderBy(asc(deletionLog.id));
	}
}

/**
 * `PlayerGameFacts`' fields and their `player_game_facts` columns, in one list (S233 AC 4), so the write, the read and
 * the JSON record type of the replace statement can't drift apart. The type is the column's SQL type in
 * `json_to_recordset`. It is also the one list the replace statement's change comparison (`changed`, S230 review) and
 * its upsert's equal-row skip are built from: a new `player_game_facts` column must be added here (S237's `barrels`
 * is), or a re-extraction that changes only it would leave `extracted_at` and the stored row as they were.
 */
const FACT_COLUMNS: readonly (readonly [keyof PlayerGameFacts, string, "integer" | "double precision" | "text"])[] = [
	["playerId", "player_id", "integer"],
	["role", "role", "text"],
	["teamId", "team_id", "integer"],
	["plateAppearances", "plate_appearances", "integer"],
	["strikeouts", "strikeouts", "integer"],
	["walks", "walks", "integer"],
	["battedBalls", "batted_balls", "integer"],
	["launchSpeedSum", "launch_speed_sum", "double precision"],
	["launchSpeedMax", "launch_speed_max", "double precision"],
	["hardHitBalls", "hard_hit_balls", "integer"],
	["barrels", "barrels", "integer"],
	["pitches", "pitches", "integer"],
	["swings", "swings", "integer"],
	["whiffs", "whiffs", "integer"],
	["zonePitches", "zone_pitches", "integer"],
	["outOfZonePitches", "out_of_zone_pitches", "integer"],
	["chases", "chases", "integer"],
	["trackedSwings", "tracked_swings", "integer"],
	["batSpeedSum", "bat_speed_sum", "double precision"],
	["fourSeamPitches", "four_seam_pitches", "integer"],
	["fourSeamSpeedSum", "four_seam_speed_sum", "double precision"],
	["fourSeamSpinPitches", "four_seam_spin_pitches", "integer"],
	["fourSeamSpinSum", "four_seam_spin_sum", "double precision"],
	["curveballSpinPitches", "curveball_spin_pitches", "integer"],
	["curveballSpinSum", "curveball_spin_sum", "double precision"],
	["extensionPitches", "extension_pitches", "integer"],
	["extensionSum", "extension_sum", "double precision"],
];

/**
 * `PitchTypeCounts`' fields and their columns (S230 AC 2–4), in `PITCH_TYPE_COUNT_FIELDS`' order: the columns of
 * `player_game_pitch_type_facts` and `player_pitch_type_results`, and the order of each entry's counts in a per-game
 * totals blob. Built from the domain's one list, so the write, the reads and the blob can't drift apart.
 */
const PITCH_TYPE_COUNT_COLUMNS: readonly (readonly [keyof PitchTypeCounts, string])[] = PITCH_TYPE_COUNT_FIELDS.map((field) => [field, field.replace(/[A-Z]/g, (c) => `_${c.toLowerCase()}`)] as const);

/** A results-by-pitch-type row's key columns and counts, with their `json_to_recordset` types (S230 AC 2). */
const PITCH_TYPE_FACT_COLUMNS: readonly (readonly [keyof PlayerGamePitchTypeFacts, string, "integer" | "text"])[] = [
	["playerId", "player_id", "integer"],
	["role", "role", "text"],
	["pitchType", "pitch_type", "text"],
	...PITCH_TYPE_COUNT_COLUMNS.map(([field, column]) => [field, column, "integer"] as const),
];

/** A row's counts as `PitchTypeCounts` (an integer a driver hands as a string read through `Number`). */
function countsFromRow(row: Record<string, unknown>): PitchTypeCounts
{
	return Object.fromEntries(PITCH_TYPE_COUNT_COLUMNS.map(([field, column]) => [field, Number(row[column])])) as PitchTypeCounts;
}

/**
 * Whether a recorded game is due (S233 AC 5), on `r` (its `player_facts_games` row, maybe absent) and `version` (the
 * game's stored version): never claimed inside its lease, and either its version is newer than its facts' or its
 * extractor version is old (and it isn't resting), or it was recorded with an unknown type a day or more ago (whatever
 * its versions). The due statement and its claim's race re-check both read it, so the two never disagree.
 */
function playerFactsDue(r: string, version: SQL, q: PlayerFactsDueQuery): SQL
{
	const t = sql.raw(r);
	return sql`(${t}.claimed_at IS NULL OR ${t}.claimed_at <= ${q.leaseAfter})
		AND (
			((${t}.extracted_version IS NULL OR ${version} > ${t}.extracted_version OR ${t}.extractor_version < ${q.extractorVersion})
				AND (${t}.tried_at IS NULL OR ${t}.tried_at <= ${q.retryAfter}))
			OR (${t}.extracted_version IS NOT NULL AND ${t}.game_type IS NULL AND ${t}.tried_at <= ${q.unknownRetryBefore})
		)`;
}

/**
 * The due-and-claim statement (S233 AC 5–6), exported so the cost test can `EXPLAIN` the very statement the adapter
 * runs. One statement, every rule applied in the database:
 *
 * - `prior`/`base`: the sweep's cursor as this run sees it, a fresh pass when it has no row or ran at an older extractor
 *   version; its date is the stored one capped at the lookback edge (null: the edge); it is active unless resting.
 * - `recent`: the due final games of the recent dates, found through `games_official_date` and joined to their state
 *   rows by key (`LATERAL … LIMIT 1` keeps each a keyed lookup, so the cost never grows with the season).
 * - `swept`: when no recent game is due and the cursor is active, the due final games of its date.
 * - `claimed`: at most `limit` of them claimed, inserting a record for a game never recorded; the conflict branch
 *   re-checks the claim and the due rule on the committed row, so a racing run that took it first wins.
 * - `cursor`: a fresh pass's row written; and, when the sweep's date gave fewer than `limit`, its date moved one back by
 *   compare-and-set on the old row (or, past the season floor, its pass ended and rested), so two overlapping runs
 *   can't both move it; a run at an older extractor version than the stored pass's (an old Worker during a deploy)
 *   never writes it.
 *
 * It answers one row: the claimed games (each with its schedule day's listings, their game types and team ids, from
 * `schedule_days`) and whether the cursor moved. It reads no game's document.
 */
export function playerFactsDueStatement(q: PlayerFactsDueQuery): SQL
{
	const finals = sql`ARRAY[${sql.join(q.finalCodes.map((code) => sql`${code}`), sql`, `)}]::text[]`;
	// Never `g.document`: a column of it here would be read (its TOAST pages decompressed) for every due row the sort
	// sees, before the limit (S233 AC 5: a document is read only to extract it). Team ids come from the schedule day.
	const candidate = (dates: SQL) => sql`SELECT g.game_pk, g.official_date, g.version, s.code, r.game_type AS recorded_type
		FROM games g
		JOIN LATERAL (SELECT gs.document->'status'->>'codedGameState' AS code FROM game_states gs WHERE gs.game_pk = g.game_pk LIMIT 1) s ON true
		LEFT JOIN LATERAL (SELECT * FROM player_facts_games pf WHERE pf.game_pk = g.game_pk LIMIT 1) r ON true
		WHERE ${dates} AND g.official_date >= ${q.seasonFloor} AND s.code = ANY(${finals}) AND ${playerFactsDue("r", sql`g.version`, q)}
		ORDER BY g.official_date, g.game_pk
		LIMIT ${q.limit}`;
	return sql`WITH prior AS (
		SELECT * FROM player_facts_sweep WHERE id = 1
	), base AS (
		SELECT p.id IS NULL OR p.pass_extractor_version < ${q.extractorVersion} AS fresh,
			p.sweep_date AS old_date, p.pass_extractor_version AS old_version, p.passes_finished AS old_passes,
			CASE WHEN p.id IS NULL OR p.pass_extractor_version < ${q.extractorVersion} THEN NULL ELSE p.sweep_date END AS base_date,
			CASE WHEN p.id IS NULL OR p.pass_extractor_version < ${q.extractorVersion} THEN 0 ELSE p.passes_finished END AS base_passes,
			CASE WHEN p.id IS NULL OR p.pass_extractor_version < ${q.extractorVersion} THEN NULL ELSE p.rest_until END AS base_rest,
			CASE WHEN p.id IS NULL OR p.pass_extractor_version < ${q.extractorVersion} THEN ${q.at} ELSE p.pass_started_at END AS base_started,
			LEAST(COALESCE(CASE WHEN p.id IS NULL OR p.pass_extractor_version < ${q.extractorVersion} THEN NULL ELSE p.sweep_date END, ${q.sweepEdge}), ${q.sweepEdge}) AS day
		FROM (SELECT 1) one LEFT JOIN prior p ON true
	), recent AS (
		${candidate(sql`g.official_date BETWEEN ${q.recentFrom} AND ${q.recentTo}`)}
	), active AS (
		SELECT * FROM base WHERE (base_rest IS NULL OR base_rest <= ${q.at}) AND NOT EXISTS (SELECT 1 FROM recent)
	), swept AS (
		${candidate(sql`g.official_date = (SELECT day FROM active)`)}
	), picked AS (
		SELECT *, 'recent' AS source FROM recent UNION ALL SELECT *, 'sweep' AS source FROM swept
	), claimed AS (
		INSERT INTO player_facts_games (game_pk, season, official_date, claimed_at)
		SELECT game_pk, substr(official_date, 1, 4)::integer, official_date, ${q.at} FROM picked
		ON CONFLICT (game_pk) DO UPDATE SET claimed_at = excluded.claimed_at
		WHERE ${playerFactsDue("player_facts_games", sql`(SELECT gv.version FROM games gv WHERE gv.game_pk = player_facts_games.game_pk)`, q)}
		RETURNING game_pk
	), next AS (
		SELECT b.*, a.day IS NOT NULL AND (SELECT count(*) FROM swept) < ${q.limit} AS move,
			to_char(b.day::date - 1, 'YYYY-MM-DD') AS moved_day
		FROM base b LEFT JOIN active a ON true
	), cursor AS (
		INSERT INTO player_facts_sweep (id, sweep_date, pass_extractor_version, passes_finished, pass_started_at, rest_until)
		SELECT 1,
			CASE WHEN NOT move THEN base_date WHEN moved_day < ${q.seasonFloor} THEN NULL ELSE moved_day END,
			${q.extractorVersion},
			CASE WHEN move AND moved_day < ${q.seasonFloor} THEN base_passes + 1 ELSE base_passes END,
			CASE WHEN move AND base_rest IS NOT NULL THEN ${q.at} ELSE base_started END,
			CASE WHEN move AND moved_day < ${q.seasonFloor} THEN ${q.restUntil} WHEN move THEN NULL ELSE base_rest END
		FROM next WHERE fresh OR move
		ON CONFLICT (id) DO UPDATE SET sweep_date = excluded.sweep_date, pass_extractor_version = excluded.pass_extractor_version,
			passes_finished = excluded.passes_finished, pass_started_at = excluded.pass_started_at, rest_until = excluded.rest_until
		WHERE player_facts_sweep.sweep_date IS NOT DISTINCT FROM (SELECT old_date FROM base)
			AND player_facts_sweep.pass_extractor_version IS NOT DISTINCT FROM (SELECT old_version FROM base)
			AND player_facts_sweep.passes_finished IS NOT DISTINCT FROM (SELECT old_passes FROM base)
			AND player_facts_sweep.pass_extractor_version <= ${q.extractorVersion}
		RETURNING 1
	)
	SELECT ((SELECT count(*) FROM cursor) > 0 AND (SELECT move FROM next))::integer AS moved,
		(SELECT count(*) FROM recent)::integer AS recent_count,
		(SELECT coalesce(jsonb_agg(jsonb_build_object(
			'gamePk', p.game_pk, 'officialDate', p.official_date, 'version', p.version,
			'statusCode', p.code, 'recordedType', p.recorded_type, 'source', p.source,
			'dayGames', (SELECT jsonb_agg(jsonb_build_object('gamePk', x->'gamePk', 'gameType', x->'gameType',
					'homeTeamId', x->'teams'->'home'->'id', 'awayTeamId', x->'teams'->'away'->'id'))
				FROM schedule_days sd, jsonb_array_elements(sd.document->'games') x WHERE sd.date = p.official_date)
		) ORDER BY p.official_date, p.game_pk), '[]'::jsonb) FROM picked p WHERE p.game_pk IN (SELECT game_pk FROM claimed)) AS games`;
}

/**
 * The batch gate's one statement (S233 AC 7): the season's newest extraction, when a game's facts last changed (a
 * backward scan of the `(season, extracted_at)` index, one row), whether a claim made after `leaseAfter` holds a game of the season (a range
 * scan of the partial `claimed_at` index, which holds only claimed rows) and the sweep's row. Exported for the cost test.
 */
export function playerFactsGateStatement(season: number, leaseAfter: string): SQL
{
	return sql`SELECT
		(SELECT max(extracted_at) FROM player_facts_games WHERE season = ${season}) AS newest,
		EXISTS (SELECT 1 FROM player_facts_games WHERE claimed_at IS NOT NULL AND claimed_at > ${leaseAfter} AND season = ${season}) AS claimed,
		w.passes_finished, w.pass_extractor_version
	FROM (SELECT 1) one LEFT JOIN player_facts_sweep w ON w.id = 1`;
}

/** A `player_game_facts` row as `PlayerGameFacts` (doubles come back as numbers; a driver handing strings is read through `Number`). */
function factsFromRow(row: Record<string, unknown>): PlayerGameFacts
{
	const facts: Record<string, unknown> = {};
	for (const [field, column, type] of FACT_COLUMNS)
	{
		const value = row[column];
		facts[field] = type === "text" || value === null ? value : Number(value);
	}
	return facts as PlayerGameFacts;
}

/**
 * BT's own player facts in Postgres (S233 AC 4): the due-and-claim statement ({@link playerFactsDueStatement}), the
 * one-statement replace, the failure record, the seed's finished pass and the batch gate's read.
 */
export class PostgresPlayerFactsRepository implements PlayerFactsRepository
{
	constructor(private readonly db: PostgresDb) {}

	async claimDueGames(query: PlayerFactsDueQuery): Promise<PlayerFactsClaim>
	{
		const { rows } = await this.db.execute(playerFactsDueStatement(query)) as unknown as { rows: { moved: number;
			recent_count: number;
			games: (PlayerFactsClaim["games"][number] & { source: "recent" | "sweep" })[] | string; }[]; };
		const row = rows[0]!;
		const games = typeof row.games === "string" ? JSON.parse(row.games) as Exclude<typeof row.games, string> : row.games;
		return {
			from: games.length === 0 ? "none" : games[0]!.source,
			games: games.map(({ source: _source, ...game }) => game),
			sweepMoved: Number(row.moved) > 0,
		};
	}

	/**
	 * One statement (S233 AC 4): the record inserted or, on its key, updated only when the write is newer (its version
	 * above `extracted_version`, its extractor version above the record's, or an unknown type re-read at no newer
	 * version), its claim cleared; only then the facts upserted and the game's rows the write doesn't hold deleted (keys
	 * disjoint, so the two never touch one row); a refused write still clears the claim. S230 AC 2: the game's results by
	 * pitch type are replaced the same way, by two more CTEs gated on `rec` (an upsert and a delete of the keys the write
	 * doesn't hold). `extracted_at` moves only when the stored rows change (`changed`, read on the statement's snapshot
	 * before any write, by the game's key: a row the write adds or removes, a value it changes in either table, or stored
	 * rows it files under another season or date), so a re-extraction that comes out equal (a re-check, a Savant
	 * re-store, a repair) and a factless re-record leave the batch gate's watermark (the S230 database review); an upsert
	 * leaves a row equal to the stored one as it is. A failing row (a role the CHECK refuses, a null in a NOT NULL column)
	 * fails the statement, so nothing lands.
	 */
	async replaceGameFacts(write: PlayerFactsWrite): Promise<boolean>
	{
		const incoming = JSON.stringify(write.facts.map((facts) => Object.fromEntries(FACT_COLUMNS.map(([field, column]) => [column, facts[field]]))));
		const recordType = sql.raw(FACT_COLUMNS.map(([, column, type]) => `${column} ${type}`).join(", "));
		const columns = sql.raw(FACT_COLUMNS.map(([, column]) => column).join(", "));
		const updates = sql.raw(FACT_COLUMNS.filter(([, column]) => column !== "player_id" && column !== "role").map(([, column]) => `${column} = excluded.${column}`).join(", "));
		const pitchTypes = JSON.stringify(write.pitchTypeFacts.map((row) => Object.fromEntries(PITCH_TYPE_FACT_COLUMNS.map(([field, column]) => [column, row[field]]))));
		const pitchTypeRecord = sql.raw(PITCH_TYPE_FACT_COLUMNS.map(([, column, type]) => `${column} ${type}`).join(", "));
		const pitchTypeColumns = sql.raw(PITCH_TYPE_FACT_COLUMNS.map(([, column]) => column).join(", "));
		const pitchTypeUpdates = sql.raw(PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => `${column} = excluded.${column}`).join(", "));
		// Each table's value columns, as a row, for the comparisons below (the key columns are matched on).
		const valueColumns = FACT_COLUMNS.filter(([, column]) => column !== "player_id" && column !== "role").map(([, column]) => column);
		const factValues = (alias: string) => sql.raw(`(${[`${alias}.season`, ...valueColumns.map((column) => `${alias}.${column}`)].join(", ")})`);
		const pitchTypeValues = (alias: string) => sql.raw(`(${[`${alias}.season`, ...PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => `${alias}.${column}`)].join(", ")})`);
		const incomingValues = (alias: string, columns: readonly string[]) => sql.raw(`(${[String(write.season), ...columns.map((column) => `${alias}.${column}`)].join(", ")})`);
		const result = await this.db.execute(sql`WITH incoming AS (
			SELECT * FROM json_to_recordset(${incoming}::json) AS r(${recordType})
		), incoming_types AS (
			SELECT * FROM json_to_recordset(${pitchTypes}::json) AS r(${pitchTypeRecord})
		), changed AS (
			-- Whether the write changes the game's stored rows (read by its key on this statement's snapshot): only then does
			-- extracted_at move (S230 review: an equal re-extraction leaves the batch gate's watermark).
			SELECT EXISTS (SELECT 1 FROM incoming i LEFT JOIN player_game_facts f ON f.game_pk = ${write.gamePk} AND f.player_id = i.player_id AND f.role = i.role
					WHERE f.game_pk IS NULL OR ${factValues("f")} IS DISTINCT FROM ${incomingValues("i", valueColumns)})
				OR EXISTS (SELECT 1 FROM player_game_facts f WHERE f.game_pk = ${write.gamePk} AND NOT EXISTS (SELECT 1 FROM incoming i WHERE i.player_id = f.player_id AND i.role = f.role))
				OR EXISTS (SELECT 1 FROM incoming_types i LEFT JOIN player_game_pitch_type_facts p ON p.game_pk = ${write.gamePk} AND p.player_id = i.player_id AND p.role = i.role
					AND p.pitch_type = i.pitch_type
					WHERE p.game_pk IS NULL OR ${pitchTypeValues("p")} IS DISTINCT FROM ${incomingValues("i", PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => column))})
				OR EXISTS (SELECT 1 FROM player_game_pitch_type_facts p WHERE p.game_pk = ${write.gamePk}
					AND NOT EXISTS (SELECT 1 FROM incoming_types i WHERE i.player_id = p.player_id AND i.role = p.role AND i.pitch_type = p.pitch_type))
				OR ((${write.facts.length > 0 || write.pitchTypeFacts.length > 0} OR EXISTS (SELECT 1 FROM player_game_facts f WHERE f.game_pk = ${write.gamePk})
					OR EXISTS (SELECT 1 FROM player_game_pitch_type_facts p WHERE p.game_pk = ${write.gamePk}))
					AND EXISTS (SELECT 1 FROM player_facts_games g WHERE g.game_pk = ${write.gamePk}
						AND (g.season, g.official_date) IS DISTINCT FROM (${write.season}::integer, ${write.officialDate}::text))) AS facts
		), rec AS (
			INSERT INTO player_facts_games (game_pk, season, official_date, game_type, home_team_id, away_team_id, status_code, extracted_version, extractor_version,
				extracted_at, claimed_at, tried_at)
			VALUES (${write.gamePk}, ${write.season}, ${write.officialDate}, ${write.gameType}, ${write.homeTeamId}, ${write.awayTeamId}, ${write.statusCode}, ${write.version},
				${write.extractorVersion}, CASE WHEN (SELECT facts FROM changed) THEN ${write.at} END, NULL, ${write.rest ? write.at : null})
			ON CONFLICT (game_pk) DO UPDATE SET season = excluded.season, official_date = excluded.official_date, game_type = excluded.game_type,
				home_team_id = excluded.home_team_id, away_team_id = excluded.away_team_id, status_code = excluded.status_code,
				extracted_version = excluded.extracted_version, extractor_version = excluded.extractor_version,
				extracted_at = COALESCE(excluded.extracted_at, player_facts_games.extracted_at), claimed_at = NULL, tried_at = excluded.tried_at
			WHERE player_facts_games.extracted_version IS NULL OR excluded.extracted_version > player_facts_games.extracted_version
				OR player_facts_games.extractor_version < excluded.extractor_version
				OR (player_facts_games.game_type IS NULL AND excluded.extracted_version >= player_facts_games.extracted_version)
			RETURNING game_pk
		), facts AS (
			INSERT INTO player_game_facts (season, game_pk, ${columns})
			SELECT ${write.season}, ${write.gamePk}, ${columns} FROM incoming WHERE EXISTS (SELECT 1 FROM rec)
			ON CONFLICT (game_pk, player_id, role) DO UPDATE SET season = excluded.season, ${updates}
			WHERE ${factValues("player_game_facts")} IS DISTINCT FROM ${factValues("excluded")}
			RETURNING 1
		), removed AS (
			-- Two writes of one game overlap only when a claim's lease lapsed mid-write and another run took the game. The
			-- later one waits on rec's row lock, but this DELETE scans its statement's snapshot, so it misses a row the
			-- earlier one inserted after that snapshot (facts' ON CONFLICT still sees the rows both hold). Such a player's
			-- row outlives this write until the game is next extracted: rare, and it heals.
			DELETE FROM player_game_facts f WHERE f.game_pk = ${write.gamePk} AND EXISTS (SELECT 1 FROM rec)
				AND NOT EXISTS (SELECT 1 FROM incoming i WHERE i.player_id = f.player_id AND i.role = f.role)
			RETURNING 1
		), pitch_types AS (
			-- S230 AC 2: the game's results by pitch type, replaced with its facts and record (all or none), as facts are.
			INSERT INTO player_game_pitch_type_facts (season, game_pk, ${pitchTypeColumns})
			SELECT ${write.season}, ${write.gamePk}, ${pitchTypeColumns} FROM incoming_types WHERE EXISTS (SELECT 1 FROM rec)
			ON CONFLICT (game_pk, player_id, role, pitch_type) DO UPDATE SET season = excluded.season, ${pitchTypeUpdates}
			WHERE ${pitchTypeValues("player_game_pitch_type_facts")} IS DISTINCT FROM ${pitchTypeValues("excluded")}
			RETURNING 1
		), pitch_types_removed AS (
			-- The keys the write doesn't hold, disjoint from those it upserts (the same overlap note as removed's applies).
			DELETE FROM player_game_pitch_type_facts p WHERE p.game_pk = ${write.gamePk} AND EXISTS (SELECT 1 FROM rec)
				AND NOT EXISTS (SELECT 1 FROM incoming_types i WHERE i.player_id = p.player_id AND i.role = p.role AND i.pitch_type = p.pitch_type)
			RETURNING 1
		), unclaimed AS (
			UPDATE player_facts_games SET claimed_at = NULL WHERE game_pk = ${write.gamePk} AND NOT EXISTS (SELECT 1 FROM rec) RETURNING 1
		)
		SELECT (SELECT count(*) FROM rec)::integer AS written, (SELECT count(*) FROM facts)::integer AS facts,
			(SELECT count(*) FROM removed)::integer AS removed, (SELECT count(*) FROM pitch_types)::integer AS pitch_types,
			(SELECT count(*) FROM pitch_types_removed)::integer AS pitch_types_removed, (SELECT count(*) FROM unclaimed)::integer AS unclaimed`) as unknown as { rows: { written: number }[] };
		return Number(result.rows[0]?.written ?? 0) > 0;
	}

	async failGame(gamePk: number, at: string, gameType: string | null): Promise<void>
	{
		// `SET` reads the row as it was, so each `game_type IS NULL` is the record's type before this update.
		await this.db.execute(sql`UPDATE player_facts_games SET tried_at = ${at}, claimed_at = NULL,
			game_type = COALESCE(game_type, ${gameType}::text),
			extracted_version = CASE WHEN game_type IS NULL AND ${gameType}::text IS NOT NULL THEN NULL ELSE extracted_version END,
			extractor_version = CASE WHEN game_type IS NULL AND ${gameType}::text IS NOT NULL THEN NULL ELSE extractor_version END
			WHERE game_pk = ${gamePk}`);
	}

	async finishPass(extractorVersion: number, at: string): Promise<void>
	{
		await this.db.execute(sql`INSERT INTO player_facts_sweep (id, sweep_date, pass_extractor_version, passes_finished, pass_started_at, rest_until)
			VALUES (1, NULL, ${extractorVersion}, 1, ${at}, NULL)
			ON CONFLICT (id) DO UPDATE SET sweep_date = NULL, pass_started_at = excluded.pass_started_at, rest_until = NULL,
				passes_finished = CASE WHEN player_facts_sweep.pass_extractor_version = excluded.pass_extractor_version THEN player_facts_sweep.passes_finished + 1 ELSE 1 END,
				pass_extractor_version = excluded.pass_extractor_version`);
	}

	async gateReading(season: number, leaseAfter: string): Promise<PlayerFactsGateReading>
	{
		const { rows } = await this.db.execute(playerFactsGateStatement(season, leaseAfter)) as unknown as { rows: { newest: string | null;
			claimed: boolean;
			passes_finished: number | null;
			pass_extractor_version: number | null; }[]; };
		const row = rows[0]!;
		return {
			newestExtractedAt: row.newest,
			claimed: row.claimed,
			passesFinished: Number(row.passes_finished ?? 0),
			passExtractorVersion: row.pass_extractor_version,
		};
	}

	async gameRecord(gamePk: number): Promise<PlayerFactsGameRecord | null>
	{
		const { rows } = await this.db.execute(sql`SELECT * FROM player_facts_games WHERE game_pk = ${gamePk}`) as unknown as { rows: Record<string, unknown>[] };
		const row = rows[0];
		if (!row) return null;
		return {
			gamePk: Number(row.game_pk),
			season: Number(row.season),
			officialDate: row.official_date as string,
			gameType: row.game_type as string | null,
			homeTeamId: row.home_team_id as number | null,
			awayTeamId: row.away_team_id as number | null,
			statusCode: row.status_code as string | null,
			extractedVersion: row.extracted_version as number | null,
			extractorVersion: row.extractor_version as number | null,
			extractedAt: row.extracted_at as string | null,
			claimedAt: row.claimed_at as string | null,
			triedAt: row.tried_at as string | null,
		};
	}

	async factsOf(gamePk: number): Promise<PlayerGameFacts[]>
	{
		const { rows } = await this.db.execute(sql`SELECT * FROM player_game_facts WHERE game_pk = ${gamePk}`) as unknown as { rows: Record<string, unknown>[] };
		return rows.map(factsFromRow);
	}

	async pitchTypeFactsOf(gamePk: number): Promise<PlayerGamePitchTypeFacts[]>
	{
		const { rows } = await this.db.execute(sql`SELECT * FROM player_game_pitch_type_facts WHERE game_pk = ${gamePk}`) as unknown as { rows: Record<string, unknown>[] };
		return rows.map((row) => ({
			playerId: Number(row.player_id),
			role: row.role as PlayerGamePitchTypeFacts["role"],
			pitchType: row.pitch_type as string,
			...countsFromRow(row),
		}));
	}

	async sweep(): Promise<PlayerFactsSweep | null>
	{
		const { rows } = await this.db.execute(sql`SELECT * FROM player_facts_sweep WHERE id = 1`) as unknown as { rows: Record<string, unknown>[] };
		const row = rows[0];
		return row ? {
			sweepDate: row.sweep_date as string | null,
			passExtractorVersion: Number(row.pass_extractor_version),
			passesFinished: Number(row.passes_finished),
			passStartedAt: row.pass_started_at as string,
			restUntil: row.rest_until as string | null,
		} : null;
	}
}

/** A value the driver hands back as JSON text (node-postgres for `json`) or already parsed (PGlite, `jsonb`), parsed. */
function parsedJson<T>(value: unknown): T
{
	return (typeof value === "string" ? JSON.parse(value) : value) as T;
}

/**
 * A JSON value's integer when it is a JSON number holding an integer inside Postgres's `integer` range, else null, never
 * an error (S230 review: a cast of `1.5` or `3000000000` would fail every run). Nested `CASE`s, since `AND` doesn't fix
 * the order its operands run in. The memory double's rule is the same (`Number.isInteger` and the range).
 */
function jsonInteger(value: string): string
{
	return `CASE WHEN jsonb_typeof(${value}) = 'number' THEN CASE WHEN (${value} #>> '{}') ~ '^-?[0-9]{1,10}([.]0+)?$' THEN `
		+ `CASE WHEN (${value} #>> '{}')::numeric BETWEEN ${PG_INTEGER_MIN} AND ${PG_INTEGER_MAX} THEN (${value} #>> '{}')::numeric::integer END END END`;
}

/**
 * The games that should have a row in `game_pitch_type_totals` on the dates `from` through `to` (S230 AC 3), one SQL
 * fragment the check and both writes use, so the check never fires for a game a write can't cover: each game listed
 * on a date's `schedule_days` row (read by its primary key), joined to `game_states` on `game_pk` with its
 * `official_date` equal to that date (so a game listed on two days, suspended or postponed, counts once, on its
 * current date, and a listed game with no state row has no row yet), of `season` (its date's year), regular season by
 * the listing's own type, else `R` when the day lists an `R` game (`factsGameType`'s rule: `storedGameType`,
 * `dayRegularSeason`), and its two teams from the same listing. A game id or team id that isn't an integer in
 * Postgres's range is no id ({@link jsonInteger}). The caller keeps `to` on or before `mlbToday`.
 * Columns: `game_pk`, `official_date`, `home_team_id`, `away_team_id`.
 */
export const PITCH_TYPE_TOTALS_GAMES = (season: number, from: SQL, to: SQL): SQL => sql`SELECT gs.game_pk, sd.date AS official_date,
		${sql.raw(jsonInteger("x->'teams'->'home'->'id'"))} AS home_team_id,
		${sql.raw(jsonInteger("x->'teams'->'away'->'id'"))} AS away_team_id
	FROM schedule_days sd
	CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(sd.document->'games') = 'array' THEN sd.document->'games' ELSE '[]'::jsonb END) x
	JOIN game_states gs ON gs.game_pk = ${sql.raw(jsonInteger("x->'gamePk'"))} AND gs.official_date = sd.date
	WHERE sd.date BETWEEN ${from} AND ${to} AND substr(sd.date, 1, 4) = ${String(season)}
		AND CASE WHEN jsonb_typeof(x->'gameType') = 'string' THEN x->>'gameType'
			WHEN EXISTS (SELECT 1 FROM jsonb_array_elements(sd.document->'games') y WHERE y->>'gameType' = 'R') THEN 'R' END = 'R'`;

/** `count` columns of `alias` summed (`sum(alias.c)::integer AS c`, …), in `PITCH_TYPE_COUNT_FIELDS`' order. */
function summedCounts(alias: string, as = true): SQL
{
	return sql.raw(PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => `sum(${alias}.${column})::integer${as ? ` AS ${column}` : ""}`).join(", "));
}

/** The count columns, optionally prefixed by `alias`. */
function countColumns(alias?: string): SQL
{
	return sql.raw(PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => (alias ? `${alias}.${column}` : column)).join(", "));
}

/** Whether a per-game upsert's date or totals differ from the stored row's. */
const TOTALS_DIFFER = "(game_pitch_type_totals.official_date, game_pitch_type_totals.totals) IS DISTINCT FROM (excluded.official_date, excluded.totals)";

/**
 * The per-game upsert's `SET` list (S230 AC 3): the watermark always moves (ADR-022's guard stays on it); the date, the
 * totals and `computed_at` change only when the date or totals differ, so `computed_at` is when the row's numbers last
 * changed, which the route's cache lifetime counts from.
 */
const TOTALS_UPDATES = sql.raw("season = excluded.season, watermark = excluded.watermark, "
	+ `official_date = CASE WHEN ${TOTALS_DIFFER} THEN excluded.official_date ELSE game_pitch_type_totals.official_date END, `
	+ `totals = CASE WHEN ${TOTALS_DIFFER} THEN excluded.totals ELSE game_pitch_type_totals.totals END, `
	+ `computed_at = CASE WHEN ${TOTALS_DIFFER} THEN excluded.computed_at ELSE game_pitch_type_totals.computed_at END`);

/**
 * The check (statement 1, S230 AC 4), exported so the cost test can `EXPLAIN` the very statement the adapter runs: the
 * newest season with pitch-type facts (`max(season)` on the season index, one row at any size: never `EXISTS … WHERE
 * season = …` or `DISTINCT season`, which a measured plan showed scanning every season), both candidate seasons' state
 * rows by key, S233's sweep cursor, each candidate season's newest `extracted_at` (a backward scan of S233's
 * `(season, extracted_at)` index) and the today step's conditions for `year` through {@link PITCH_TYPE_TOTALS_GAMES}
 * for today: a kept game with no row dated today, a row dated today (the `(season, official_date)` index) whose game
 * left the set, or, when today lists a kept game, a game of the season dated yesterday extracted after the today
 * watermark: yesterday's kept games through the same fragment (`yesterday`, read only for this condition), each one's
 * record by key, so a bulk re-extraction of older games never widens the read (a change to an older game waits for the
 * daily pass). Every read is keyed or an index range a date bounds.
 */
export function pitchTypeCheckStatement(q: PitchTypeCheckQuery): SQL
{
	return sql`WITH listed AS MATERIALIZED (
		${PITCH_TYPE_TOTALS_GAMES(q.year, sql`${q.today}`, sql`${q.today}`)}
	), dated AS MATERIALIZED (
		SELECT game_pk FROM game_pitch_type_totals WHERE season = ${q.year} AND official_date = ${q.today}
	), cur AS MATERIALIZED (
		SELECT today_watermark FROM player_pitch_type_aggregations WHERE season = ${q.year} AND kind = 'current'
	), yesterday AS MATERIALIZED (
		${PITCH_TYPE_TOTALS_GAMES(q.year, sql`${addDays(q.today, -1)}`, sql`${addDays(q.today, -1)}`)}
	)
	SELECT (SELECT max(season) FROM player_game_pitch_type_facts) AS newest_season,
		(SELECT coalesce(jsonb_agg(jsonb_build_object('season', a.season, 'kind', a.kind, 'watermark', a.watermark, 'ranAt', a.ran_at,
			'todayWatermark', a.today_watermark, 'todayDate', a.today_date, 'resumeDate', a.resume_date, 'writtenAt', a.written_at)), '[]'::jsonb)
			FROM player_pitch_type_aggregations a WHERE a.season BETWEEN ${q.year - 1} AND ${q.year}) AS states,
		w.passes_finished, w.pass_extractor_version,
		(SELECT max(extracted_at) FROM player_facts_games WHERE season = ${q.year}) AS newest_this,
		(SELECT max(extracted_at) FROM player_facts_games WHERE season = ${q.year - 1}) AS newest_before,
		EXISTS (SELECT 1 FROM cur) AND (
			EXISTS (SELECT 1 FROM listed l WHERE NOT EXISTS (SELECT 1 FROM dated d WHERE d.game_pk = l.game_pk))
			OR EXISTS (SELECT 1 FROM dated d WHERE NOT EXISTS (SELECT 1 FROM listed l WHERE l.game_pk = d.game_pk))
			OR (EXISTS (SELECT 1 FROM listed) AND EXISTS (SELECT 1 FROM yesterday y CROSS JOIN LATERAL (SELECT 1 FROM player_facts_games p
				WHERE p.game_pk = y.game_pk AND p.extracted_at > (SELECT today_watermark FROM cur) OFFSET 0) p))
		) AS today_due
	FROM (SELECT 1) one LEFT JOIN player_facts_sweep w ON w.id = 1`;
}

/**
 * Statement 3 (S230 AC 3–4): one run of the daily pass, or the today step, one statement of data-modifying CTEs,
 * exported so the cost tests can `EXPLAIN` it.
 *
 * - `span`: the dates rewritten. The today step: today. A daily run: from the earlier of its resume date and the earliest
 *   official date among the season's games extracted since the state row's watermark (on the season's first run, its
 *   earliest extracted game's date), for at most `PITCH_TYPE_PASS_MAX_DATES` dates, up to `bound`, today or the
 *   season's last day for a season that is over. A run that reaches `bound` completes the pass; one that doesn't leaves
 *   the next date as the resume date.
 * - `guard`: the `current` state row's compare-and-set on the values the check read (or, for the season's first run,
 *   an `INSERT … ON CONFLICT DO NOTHING`), held back while a game of the season is claimed inside its lease (S233's
 *   partial `claimed_at` index, as the gate reads it). It matches `written_at` and `resume_date` and sets `written_at`,
 *   so of two writes built from one read only the first wins; every other CTE joins its `RETURNING`, so a run that lost
 *   a race or that a claim holds back changes nothing, its state row included. A daily run moves the watermark; only
 *   one that completes (or the season's first) sets `ran_at`, and only one that completes the today watermark and date.
 *
 * The rest never joins one CTE to another, since the planner estimates `listed` (a JSON listing joined to state rows)
 * at about one row and would nest-loop any such join, rebuilding its inner side for every listed game (the S230
 * database review measured a 30-date run at 533 s that way). Each join is a keyed `LATERAL … OFFSET 0` read of a base
 * table, a `GROUP BY` or window over a `UNION ALL` of the two sides, or an `ARRAY(…)` built once:
 *
 * - `own`: each listed game's own pitch-type facts of this season by its key, with the date they are filed under, or one
 *   row with no player when it has none (not extracted for this season: facts filed under another season never count).
 * - `facts`, `daily`: the season's pitch-type facts dated through the span's end (later ones can't count), each game's
 *   rows by key (`OFFSET 0` keeps the lateral a keyed lookup a game, never a scan of every season's rows), summed per
 *   player, role, pitch type and date; read only when the span lists a game (a run over dates with none, as an
 *   off-season run past the last game, reads no facts).
 * - `members`: an extracted game's players (from `own`); an unextracted game's, every player whose latest facts this
 *   season dated on or before its date are for either of its teams: `teams` (S233's `player_game_facts`, read only when
 *   such a game is listed) folded into `stints` (a player's team from a date until his next team's), grouped with the
 *   games' `sides` by team.
 * - `probes`, `timeline`, `running`: one probe row per member and each of his keys (grouped by player) at the game's
 *   date, ordered before that date's facts, so the running sum (`SUM(…) OVER (… ROWS BETWEEN UNBOUNDED PRECEDING AND
 *   CURRENT ROW)`) at a probe is that key's latest running row dated before the game.
 * - `entries`: each probe's sums less the game's own facts filed under an earlier date, grouped; `per_player`, `blobs`:
 *   one `jsonb` per member and per listed game, grouped, a game with no members `'{}'`.
 * - `written`: one row per kept game, overwritten only from a watermark at least as new (ADR-022), its numbers and
 *   `computed_at` kept when equal ({@link TOTALS_UPDATES}); `moved`: rows of the covered dates whose game left the set.
 *   A game moved to a date before the dates a pass rewrites loses its old row if that row's date is among them, and gets
 *   a row for its new date only when a later pass covers it (at the latest once it is final and extracted).
 * - A daily run also: the other seasons' per-game rows deleted; the earlier season's totals when due (its state row
 *   compared and set, an upsert of the new keys and a delete of the keys absent from them, disjoint); the totals and state
 *   rows of seasons before the year before `year` deleted, and at most `PITCH_TYPE_RETENTION_MAX_ROWS` of their
 *   pitch-type fact rows (the rest on later runs).
 */
export function pitchTypeWriteStatement(w: PitchTypeWrite): SQL
{
	const season = w.season;
	if (w.kind === "today" && w.read === null) throw new Error("the today step runs only after the season's first daily pass");
	const claimed = sql`EXISTS (SELECT 1 FROM player_facts_games WHERE claimed_at IS NOT NULL AND claimed_at > ${w.leaseAfter} AND season = ${season})`;
	const daily = w.kind === "daily";
	const seasonStart = `${season}-01-01`;
	const seasonEnd = `${season}-12-31`;
	const bound = w.today < seasonEnd ? w.today : seasonEnd;
	const from = !daily ? sql`${w.today}::text`
		: w.read === null
			? sql`GREATEST(LEAST(COALESCE((SELECT min(official_date) FROM player_facts_games WHERE season = ${season} AND extracted_at IS NOT NULL), ${bound}::text), ${bound}::text), ${seasonStart}::text)`
			: sql`GREATEST(LEAST(COALESCE(${w.read.resumeDate}::text, ${bound}::text),
				COALESCE((SELECT min(official_date) FROM player_facts_games WHERE season = ${season} AND extracted_at > ${w.read.watermark}), ${bound}::text), ${bound}::text), ${seasonStart}::text)`;
	const to = !daily ? sql`${w.today}::text` : sql`LEAST(to_char(f.from_date::date + ${sql.raw(String(PITCH_TYPE_PASS_MAX_DATES - 1))}, 'YYYY-MM-DD'), ${bound}::text)`;
	const complete = sql`(SELECT to_date = ${bound}::text FROM span)`;
	const resume = sql`(SELECT CASE WHEN to_date = ${bound}::text THEN NULL ELSE to_char(to_date::date + 1, 'YYYY-MM-DD') END FROM span)`;
	const guard = w.read === null
		? sql`INSERT INTO player_pitch_type_aggregations (season, kind, watermark, ran_at, today_watermark, today_date, resume_date, written_at)
			SELECT ${season}, 'current', ${w.watermark}, ${w.at}, CASE WHEN ${complete} THEN ${w.watermark} END, CASE WHEN ${complete} THEN ${w.today} END, ${resume}, ${w.at}
			WHERE NOT ${claimed}
			ON CONFLICT DO NOTHING RETURNING 1`
		: sql`UPDATE player_pitch_type_aggregations SET written_at = ${w.at}, ${daily
			? sql`watermark = ${w.watermark}, resume_date = ${resume}, ran_at = CASE WHEN ${complete} THEN ${w.at} ELSE ran_at END,
				today_watermark = CASE WHEN ${complete} THEN ${w.watermark} ELSE today_watermark END, today_date = CASE WHEN ${complete} THEN ${w.today} ELSE today_date END`
			: sql`today_watermark = ${w.watermark}, today_date = ${w.today}`}
			WHERE season = ${season} AND kind = 'current' AND watermark = ${w.read.watermark} AND ran_at = ${w.read.ranAt}
				AND today_watermark IS NOT DISTINCT FROM ${w.read.todayWatermark}::text AND today_date IS NOT DISTINCT FROM ${w.read.todayDate}::text
				AND resume_date IS NOT DISTINCT FROM ${w.read.resumeDate}::text AND written_at = ${w.read.writtenAt} AND NOT ${claimed}
			RETURNING 1`;
	const gated = sql`EXISTS (SELECT 1 FROM guard)`;
	const zeros = sql.raw(PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => `0 AS ${column}`).join(", "));
	const nulls = sql.raw(PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => `NULL::integer AS ${column}`).join(", "));
	const negated = sql.raw(PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => `-o.${column} AS ${column}`).join(", "));
	const runningSums = sql.raw(PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => `sum(${column}) OVER w AS ${column}`).join(", "));
	const entry = sql.raw(`jsonb_build_array(e.role, e.pitch_type, ${PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => `e.${column}`).join(", ")})`);
	const earlier = daily && w.earlier !== null ? w.earlier : null;
	const earlierParts = earlier === null ? sql`` : sql`, earlier_guard AS (
		INSERT INTO player_pitch_type_aggregations (season, kind, watermark, ran_at, written_at) SELECT ${earlier.season}, 'earlier', ${earlier.watermark}, ${w.at}, ${w.at} WHERE ${gated}
		${earlier.read === null ? sql`ON CONFLICT DO NOTHING` : sql`ON CONFLICT (season, kind) DO UPDATE SET watermark = excluded.watermark, ran_at = excluded.ran_at, written_at = excluded.written_at
			WHERE player_pitch_type_aggregations.watermark = ${earlier.read.watermark} AND player_pitch_type_aggregations.ran_at = ${earlier.read.ranAt}
				AND player_pitch_type_aggregations.written_at = ${earlier.read.writtenAt}`}
		RETURNING 1
	), earlier_new AS MATERIALIZED (
		SELECT f.player_id, f.role, f.pitch_type, ${summedCounts("f")}
		FROM player_facts_games g CROSS JOIN LATERAL (SELECT * FROM player_game_pitch_type_facts p WHERE p.game_pk = g.game_pk OFFSET 0) f
		WHERE g.season = ${earlier.season} AND EXISTS (SELECT 1 FROM earlier_guard) GROUP BY f.player_id, f.role, f.pitch_type
	), earlier_upsert AS (
		INSERT INTO player_pitch_type_results (season, player_id, role, pitch_type, ${countColumns()})
		SELECT ${earlier.season}, player_id, role, pitch_type, ${countColumns()} FROM earlier_new
		ON CONFLICT (season, player_id, role, pitch_type) DO UPDATE SET ${sql.raw(PITCH_TYPE_COUNT_COLUMNS.map(([, column]) => `${column} = excluded.${column}`).join(", "))}
		RETURNING 1
	), earlier_stale AS (
		-- The stored keys the new totals don't hold, grouped rather than joined, by their row's ctid.
		SELECT (array_agg(stored) FILTER (WHERE stored IS NOT NULL))[1] AS stored
		FROM (SELECT r.player_id, r.role, r.pitch_type, r.ctid AS stored FROM player_pitch_type_results r WHERE r.season = ${earlier.season} AND EXISTS (SELECT 1 FROM earlier_guard)
			UNION ALL SELECT player_id, role, pitch_type, NULL::tid FROM earlier_new) u
		GROUP BY player_id, role, pitch_type HAVING bool_and(stored IS NOT NULL)
	), earlier_removed AS (
		DELETE FROM player_pitch_type_results r WHERE r.ctid = ANY (ARRAY(SELECT stored FROM earlier_stale))
		RETURNING 1
	)`;
	const dailyParts = !daily ? sql`` : sql`, other_seasons AS (
		DELETE FROM game_pitch_type_totals t WHERE ${gated} AND (t.season < ${season} OR t.season > ${season}) RETURNING 1
	), retired_facts AS (
		-- A batch a run, so the delete never grows with a season.
		DELETE FROM player_game_pitch_type_facts WHERE ${gated}
			AND ctid = ANY (ARRAY(SELECT ctid FROM player_game_pitch_type_facts WHERE season < ${w.year - 1} LIMIT ${PITCH_TYPE_RETENTION_MAX_ROWS}))
		RETURNING 1
	), retired_results AS (
		DELETE FROM player_pitch_type_results WHERE ${gated} AND season < ${w.year - 1} RETURNING 1
	), retired_states AS (
		DELETE FROM player_pitch_type_aggregations WHERE ${gated} AND season < ${w.year - 1} RETURNING 1
	)${earlierParts}`;
	return sql`WITH span AS MATERIALIZED (
		SELECT f.from_date, ${to} AS to_date FROM (SELECT ${from} AS from_date) f
	), guard AS (
		${guard}
	), listed AS MATERIALIZED (
		${PITCH_TYPE_TOTALS_GAMES(season, sql`(SELECT from_date FROM span)`, sql`(SELECT to_date FROM span)`)}
	), own AS MATERIALIZED (
		SELECT l.game_pk, l.official_date, l.home_team_id, l.away_team_id, o.d, o.player_id, o.role, o.pitch_type, ${countColumns("o")}
		FROM listed l LEFT JOIN LATERAL (SELECT g.official_date AS d, p.player_id, p.role, p.pitch_type, ${countColumns("p")}
			FROM player_facts_games g JOIN player_game_pitch_type_facts p ON p.game_pk = g.game_pk WHERE g.game_pk = l.game_pk AND g.season = ${season} OFFSET 0) o ON true
		WHERE ${gated}
	), facts AS MATERIALIZED (
		SELECT f.game_pk, f.player_id, f.role, f.pitch_type, g.official_date AS d, ${countColumns("f")}
		FROM player_facts_games g CROSS JOIN LATERAL (SELECT * FROM player_game_pitch_type_facts p WHERE p.game_pk = g.game_pk OFFSET 0) f
		WHERE g.season = ${season} AND g.official_date <= (SELECT to_date FROM span) AND ${gated} AND EXISTS (SELECT 1 FROM listed)
	), daily AS MATERIALIZED (
		SELECT player_id, role, pitch_type, d, ${summedCounts("f")} FROM facts f GROUP BY player_id, role, pitch_type, d
	), sides AS MATERIALIZED (
		SELECT o.game_pk, o.official_date, t.team_id FROM own o CROSS JOIN LATERAL (VALUES (o.home_team_id), (o.away_team_id)) t(team_id)
		WHERE o.player_id IS NULL AND t.team_id IS NOT NULL
	), teams AS MATERIALIZED (
		SELECT pf.player_id, pf.team_id, g.official_date AS d, g.game_pk
		FROM player_facts_games g CROSS JOIN LATERAL (SELECT player_id, team_id FROM player_game_facts f WHERE f.game_pk = g.game_pk OFFSET 0) pf
		WHERE g.season = ${season} AND g.official_date <= (SELECT to_date FROM span) AND EXISTS (SELECT 1 FROM sides)
	), stints AS MATERIALIZED (
		SELECT player_id, team_id, d AS from_d, lead(d) OVER (PARTITION BY player_id ORDER BY d, game_pk) AS until_d
		FROM (SELECT player_id, team_id, d, game_pk, lag(team_id) OVER (PARTITION BY player_id ORDER BY d, game_pk) AS before FROM teams) t
		WHERE before IS DISTINCT FROM team_id
	), members AS MATERIALIZED (
		SELECT DISTINCT game_pk, official_date, player_id FROM own WHERE player_id IS NOT NULL
		UNION ALL
		SELECT DISTINCT (g->>0)::integer, g->>1, (s->>0)::integer
		FROM (SELECT team_id, jsonb_agg(jsonb_build_array(game_pk, official_date)) FILTER (WHERE game_pk IS NOT NULL) AS games,
				jsonb_agg(jsonb_build_array(player_id, from_d, until_d)) FILTER (WHERE player_id IS NOT NULL) AS stints
			FROM (SELECT team_id, game_pk, official_date, NULL::integer AS player_id, NULL::text AS from_d, NULL::text AS until_d FROM sides
				UNION ALL SELECT team_id, NULL, NULL, player_id, from_d, until_d FROM stints) u
			GROUP BY team_id) tg
		CROSS JOIN LATERAL jsonb_array_elements(coalesce(tg.games, '[]'::jsonb)) g
		CROSS JOIN LATERAL jsonb_array_elements(coalesce(tg.stints, '[]'::jsonb)) s
		WHERE s->>1 <= g->>1 AND (s->>2 IS NULL OR g->>1 < s->>2)
	), probes AS (
		SELECT player_id, jsonb_agg(jsonb_build_array(role, pitch_type)) FILTER (WHERE role IS NOT NULL) AS keys,
			jsonb_agg(jsonb_build_array(game_pk, official_date)) FILTER (WHERE game_pk IS NOT NULL) AS games
		FROM (SELECT DISTINCT player_id, role, pitch_type, NULL::integer AS game_pk, NULL::text AS official_date FROM daily
			UNION ALL SELECT player_id, NULL, NULL, game_pk, official_date FROM members) u
		GROUP BY player_id
	), timeline AS (
		SELECT player_id, role, pitch_type, d, 1 AS seq, NULL::integer AS game_pk, ${countColumns()} FROM daily
		UNION ALL
		SELECT p.player_id, k->>0, k->>1, g->>1, 0, (g->>0)::integer, ${zeros}
		FROM probes p CROSS JOIN LATERAL jsonb_array_elements(coalesce(p.keys, '[]'::jsonb)) k CROSS JOIN LATERAL jsonb_array_elements(coalesce(p.games, '[]'::jsonb)) g
	), running AS (
		SELECT game_pk, player_id, role, pitch_type, d, seq, ${runningSums} FROM timeline
		WINDOW w AS (PARTITION BY player_id, role, pitch_type ORDER BY d, seq ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
	), entries AS (
		-- Each probe's sums, less the game's own facts filed under an earlier date (a suspended game's), grouped.
		SELECT game_pk, player_id, role, pitch_type, ${summedCounts("e")}
		FROM (SELECT game_pk, player_id, role, pitch_type, ${countColumns()} FROM running WHERE seq = 0
			UNION ALL SELECT o.game_pk, o.player_id, o.role, o.pitch_type, ${negated} FROM own o WHERE o.player_id IS NOT NULL AND o.d < o.official_date) e
		GROUP BY game_pk, player_id, role, pitch_type
	), per_player AS MATERIALIZED (
		SELECT e.game_pk, e.player_id,
			coalesce(jsonb_agg(${entry} ORDER BY e.role COLLATE "C", e.pitch_type COLLATE "C") FILTER (WHERE e.role IS NOT NULL AND (e.pitches > 0 OR e.plate_appearances > 0)), '[]'::jsonb) AS arr
		FROM (SELECT game_pk, player_id, role, pitch_type, ${countColumns()} FROM entries
			UNION ALL SELECT game_pk, player_id, NULL, NULL, ${nulls} FROM members) e
		GROUP BY e.game_pk, e.player_id
	), blobs AS (
		SELECT game_pk, max(official_date) AS official_date, coalesce(jsonb_object_agg(player_id::text, arr) FILTER (WHERE player_id IS NOT NULL), '{}'::jsonb) AS totals
		FROM (SELECT game_pk, NULL::text AS official_date, player_id, arr FROM per_player UNION ALL SELECT game_pk, official_date, NULL, NULL FROM listed) u
		GROUP BY game_pk
	), written AS (
		INSERT INTO game_pitch_type_totals (game_pk, season, official_date, watermark, computed_at, totals)
		SELECT game_pk, ${season}, official_date, ${w.watermark}, ${w.at}, totals FROM blobs WHERE ${gated}
		ON CONFLICT (game_pk) DO UPDATE SET ${TOTALS_UPDATES} WHERE excluded.watermark >= game_pitch_type_totals.watermark
		RETURNING computed_at = ${w.at} AS changed
	), moved AS (
		DELETE FROM game_pitch_type_totals t WHERE ${gated} AND t.season = ${season}
			AND t.official_date BETWEEN (SELECT from_date FROM span) AND (SELECT to_date FROM span)
			AND NOT (t.game_pk = ANY (ARRAY(SELECT game_pk FROM listed)))
		RETURNING 1
	)${dailyParts}
	SELECT (SELECT count(*) FROM guard)::integer AS won, (SELECT from_date FROM span) AS from_date, (SELECT to_date FROM span) AS to_date,
		${complete} AS complete,
		(SELECT count(*) FROM written)::integer AS rows, (SELECT count(*) FROM written WHERE changed)::integer AS changed, (SELECT count(*) FROM moved)::integer AS moved,
		${daily ? sql`(SELECT count(*) FROM other_seasons)::integer` : sql`0`} AS other_seasons,
		${earlier !== null ? sql`(SELECT count(*) FROM earlier_upsert)::integer` : sql`0`} AS earlier_rows,
		${earlier !== null ? sql`(SELECT count(*) FROM earlier_removed)::integer` : sql`0`} AS earlier_removed,
		${daily ? sql`((SELECT count(*) FROM retired_facts) + (SELECT count(*) FROM retired_results) + (SELECT count(*) FROM retired_states))::integer` : sql`0`} AS retired`;
}

/** A totals blob (player id → `[role, pitchType, …counts]`) as `PitchTypePlayerTotals`, players by id, entries as stored. */
function playersFromBlob(blob: Record<string, (string | number)[][]>): PitchTypePlayerTotals[]
{
	return Object.entries(blob).map(([playerId, entries]) => ({
		playerId: Number(playerId),
		entries: entries.map(([role, pitchType, ...counts]) => ({
			role: role as PitchTypeEntry["role"],
			pitchType: String(pitchType),
			...Object.fromEntries(PITCH_TYPE_COUNT_COLUMNS.map(([field], i) => [field, Number(counts[i])])) as PitchTypeCounts,
		})),
	})).sort((a, b) => a.playerId - b.playerId);
}

/** A `game_pitch_type_totals` row as `PitchTypeGameTotals`. */
function gameTotalsFromRow(row: Record<string, unknown>): PitchTypeGameTotals
{
	return {
		gamePk: Number(row.game_pk),
		season: Number(row.season),
		officialDate: row.official_date as string,
		watermark: row.watermark as string,
		computedAt: row.computed_at as string,
		players: playersFromBlob(parsedJson(row.totals)),
	};
}

/** A `player_pitch_type_aggregations` row as `PitchTypeAggregationState`. */
function stateFromRow(row: Record<string, unknown>): PitchTypeAggregationState
{
	return {
		season: Number(row.season),
		kind: row.kind as PitchTypeAggregationState["kind"],
		watermark: row.watermark as string,
		ranAt: (row.ran_at ?? row.ranAt) as string,
		todayWatermark: (row.today_watermark ?? row.todayWatermark ?? null) as string | null,
		todayDate: (row.today_date ?? row.todayDate ?? null) as string | null,
		resumeDate: (row.resume_date ?? row.resumeDate ?? null) as string | null,
		writtenAt: (row.written_at ?? row.writtenAt) as string,
	};
}

/**
 * BT's results by pitch type in Postgres (S230 AC 3–6): the check ({@link pitchTypeCheckStatement}), the one-statement
 * daily pass and today step ({@link pitchTypeWriteStatement}), and the route's reads.
 */
export class PostgresPitchTypeResultsRepository implements PitchTypeResultsRepository
{
	constructor(private readonly db: PostgresDb) {}

	async check(query: PitchTypeCheckQuery): Promise<PitchTypeCheckReading>
	{
		const { rows } = await this.db.execute(pitchTypeCheckStatement(query)) as unknown as { rows: Record<string, unknown>[] };
		const row = rows[0]!;
		return {
			newestFactsSeason: row.newest_season === null ? null : Number(row.newest_season),
			states: parsedJson<Record<string, unknown>[]>(row.states).map(stateFromRow),
			passesFinished: Number(row.passes_finished ?? 0),
			passExtractorVersion: row.pass_extractor_version === null ? null : Number(row.pass_extractor_version),
			newestExtractedAt: {
				[query.year]: row.newest_this as string | null,
				[query.year - 1]: row.newest_before as string | null,
			},
			todayDue: row.today_due === true,
		};
	}

	async write(write: PitchTypeWrite): Promise<PitchTypeWriteResult>
	{
		const { rows } = await this.db.execute(pitchTypeWriteStatement(write)) as unknown as { rows: Record<string, unknown>[] };
		const row = rows[0]!;
		const written = Number(row.won) > 0;
		return {
			written,
			from: written ? row.from_date as string : null,
			to: written ? row.to_date as string : null,
			complete: written && row.complete === true,
			rows: Number(row.rows),
			changed: Number(row.changed),
			moved: Number(row.moved),
			otherSeasons: Number(row.other_seasons),
			earlierRows: Number(row.earlier_rows),
			earlierRemoved: Number(row.earlier_removed),
			retired: Number(row.retired),
		};
	}

	async gameReading(gamePk: number): Promise<PitchTypeGameReading>
	{
		const { rows } = await this.db.execute(sql`WITH st AS (
			SELECT official_date FROM game_states WHERE game_pk = ${gamePk}
		), rec AS (
			SELECT season, official_date, game_type, extracted_at, EXISTS (SELECT 1 FROM player_game_pitch_type_facts p WHERE p.game_pk = ${gamePk}) AS extracted
			FROM player_facts_games WHERE game_pk = ${gamePk}
		)
		SELECT (SELECT official_date FROM st) AS state_date,
			(SELECT jsonb_build_object('season', season, 'officialDate', official_date, 'gameType', game_type, 'extracted', extracted, 'extractedAt', extracted_at) FROM rec) AS record,
			EXISTS (SELECT 1 FROM player_pitch_type_aggregations a WHERE a.season = (SELECT season FROM rec) AND a.kind = 'earlier') AS earlier_totals,
			CASE WHEN NOT EXISTS (SELECT 1 FROM rec WHERE game_type IS NOT NULL) THEN
				(SELECT jsonb_agg(jsonb_build_object('gamePk', x->'gamePk', 'gameType', x->'gameType'))
					FROM schedule_days sd, jsonb_array_elements(sd.document->'games') x
					WHERE sd.date = coalesce((SELECT official_date FROM st), (SELECT official_date FROM rec))) END AS day_games,
			(SELECT to_jsonb(t) FROM game_pitch_type_totals t WHERE t.game_pk = ${gamePk}) AS totals,
			(SELECT max(season) FROM player_game_pitch_type_facts) AS newest_season`) as unknown as { rows: Record<string, unknown>[] };
		const row = rows[0]!;
		const record = row.record === null ? null : parsedJson<{ season: number;
			officialDate: string;
			gameType: string | null;
			extracted: boolean;
			extractedAt: string | null; }>(row.record);
		const dayGames = row.day_games === null || row.day_games === undefined ? null : parsedJson<{ gamePk: unknown;
			gameType?: unknown; }[]>(row.day_games);
		return {
			stateDate: (row.state_date ?? null) as string | null,
			record,
			earlierTotals: row.earlier_totals === true,
			listedType: record?.gameType ?? factsGameType(gamePk, dayGames),
			totals: row.totals === null ? null : gameTotalsFromRow(parsedJson(row.totals)),
			newestFactsSeason: row.newest_season === null ? null : Number(row.newest_season),
		};
	}

	async seasonTotals(season: number, gamePk: number): Promise<PitchTypePlayerTotals[]>
	{
		const { rows } = await this.db.execute(sql`SELECT p.player_id, r.role, r.pitch_type, ${countColumns("r")}
			FROM (SELECT DISTINCT player_id FROM player_game_pitch_type_facts WHERE game_pk = ${gamePk}) p
			LEFT JOIN player_pitch_type_results r ON r.season = ${season} AND r.player_id = p.player_id
			ORDER BY p.player_id, r.role COLLATE "C", r.pitch_type COLLATE "C"`) as unknown as { rows: Record<string, unknown>[] };
		const players = new Map<number, PitchTypePlayerTotals>();
		for (const row of rows)
		{
			const playerId = Number(row.player_id);
			const found = players.get(playerId) ?? {
				playerId,
				entries: [],
			};
			players.set(playerId, found);
			if (row.role !== null) found.entries.push({
				role: row.role as PitchTypeEntry["role"],
				pitchType: row.pitch_type as string,
				...countsFromRow(row),
			});
		}
		return [...players.values()];
	}

	async state(season: number, kind: PitchTypeAggregationKind): Promise<PitchTypeAggregationState | null>
	{
		const { rows } = await this.db.execute(sql`SELECT * FROM player_pitch_type_aggregations WHERE season = ${season} AND kind = ${kind}`) as unknown as { rows: Record<string, unknown>[] };
		return rows[0] ? stateFromRow(rows[0]) : null;
	}

	async gameTotals(gamePk: number): Promise<PitchTypeGameTotals | null>
	{
		const { rows } = await this.db.execute(sql`SELECT * FROM game_pitch_type_totals WHERE game_pk = ${gamePk}`) as unknown as { rows: Record<string, unknown>[] };
		return rows[0] ? gameTotalsFromRow(rows[0]) : null;
	}
}

/** A `PlayerGameFacts` field's `player_game_facts` column ({@link FACT_COLUMNS}, the one list of them). */
function factColumn(field: keyof PlayerGameFacts): string
{
	const found = FACT_COLUMNS.find(([name]) => name === field);
	if (!found) throw new Error(`no player_game_facts column for ${field}`);
	return found[1];
}

/**
 * Each fact column a metric of `PERCENTILE_METRICS` reads (its value, its pool's line and its minimum), with how a
 * season's games fold it: `max` for a maximum value, `sum` for everything else.
 */
function percentileTotals(): [string, "sum" | "max"][]
{
	const folds = new Map<string, "sum" | "max">();
	for (const metric of PERCENTILE_METRICS)
	{
		if (metric.value.kind === "max") folds.set(factColumn(metric.value.of), "max");
		else
		{
			folds.set(factColumn(metric.value.sum), "sum");
			folds.set(factColumn(metric.value.count), "sum");
		}
		if (metric.pool.line !== null) folds.set(factColumn(metric.pool.line.count), "sum");
		folds.set(factColumn(metric.minimum.count), "sum");
	}
	return [...folds];
}

/**
 * The ranking statement (S237 AC 2), built from `PERCENTILE_METRICS` so no metric's rule is written twice, and exported
 * so the cost test can `EXPLAIN` the very statement the adapter runs. One statement of CTEs:
 *
 * - `guard`, first: the season's state row compared and set on the watermark and ranked-at the gate read (a season's
 *   first ranking inserts it, `ON CONFLICT DO NOTHING`); every other CTE joins its `RETURNING` (through `games`, or
 *   `EXISTS`), so of two rankings from one gate reading only the first changes anything (S230 AC 4's pattern).
 * - `games`: the season's records in `player_facts_games` (its `(season, extracted_at)` index); `team_games`: the league's
 *   largest count of regular-season games any team played to the end (`TEAM_GAME_STATUS_CODES`), from the records' team
 *   ids, so a traded player meets the same line as everyone; `totals`: each player's season sums (a maximum for max exit
 *   velocity) of the season's facts, read a game at a time by key (`LATERAL … OFFSET 0`), never by a `WHERE season = …`
 *   scan, which let the planner read both seasons (S230's review).
 * - `candidates`: one row per player and metric in the metric's pool (its line times the team games, a scalar subquery
 *   run once) and over its minimum count; `ranked`: `percent_rank()` over each metric's pool, ordered so the better value
 *   ranks higher (negated where lower is better), as `numeric` (Postgres's `round` on `numeric` rounds half away from
 *   zero), `round(100 × percent_rank)` with 0 shown as 1; a pool of one ranks no one.
 * - `upserted` and `removed`: the season's rows replaced as an upsert of the new keys (a row left as it is when equal)
 *   and a delete of the stored keys the new set doesn't hold: disjoint keys, never a delete and re-insert of one key.
 *
 * It needs no claim guard: each ranking re-reads the whole season, the gate holds it while a game of the season is
 * claimed inside its lease, and a game claimed after the gate's reading is written with its own run's start time as
 * `extracted_at` (`extractDuePlayerFacts`' `at`), newer than the watermark stored here, except when that run stalled
 * before its claim until after a later run's write (the agent's reading: rare, and such a write is ranked by the next
 * ranking any later extraction makes due). No TypeScript copy of the formula exists.
 */
export function playerPercentileRankStatement(w: PlayerPercentileRankWrite): SQL
{
	const guard = w.read === null
		? sql`INSERT INTO player_percentile_rankings (season, watermark, ranked_at) VALUES (${w.season}, ${w.watermark}, ${w.at}) ON CONFLICT DO NOTHING RETURNING 1`
		: sql`UPDATE player_percentile_rankings SET watermark = ${w.watermark}, ranked_at = ${w.at}
			WHERE season = ${w.season} AND watermark = ${w.read.watermark} AND ranked_at = ${w.read.rankedAt} RETURNING 1`;
	const finals = sql`ARRAY[${sql.join(TEAM_GAME_STATUS_CODES.map((code) => sql`${code}`), sql`, `)}]::text[]`;
	const totals = sql.raw(percentileTotals().map(([column, fold]) => `${fold}(f.${column}) AS ${column}`).join(", "));
	const candidates = sql.join(PERCENTILE_METRICS.map((metric) =>
	{
		const value = metric.value.kind === "max"
			? sql.raw(`t.${factColumn(metric.value.of)}`)
			: sql`${sql.raw(`t.${factColumn(metric.value.sum)}::double precision`)} * ${metric.value.scale}::double precision / ${sql.raw(`t.${factColumn(metric.value.count)}`)}`;
		const line = metric.pool.line === null ? sql`true`
			: sql`${sql.raw(`t.${factColumn(metric.pool.line.count)}`)} >= ${metric.pool.line.perTeamGame}::numeric * (SELECT n FROM team_games)`;
		return sql`SELECT t.player_id, ${metric.id}::text AS metric, ${metric.direction === "lower"}::boolean AS lower_better, (${value}) AS value
			FROM totals t WHERE t.role = ${metric.side} AND ${sql.raw(`t.${factColumn(metric.minimum.count)}`)} >= ${metric.minimum.atLeast}::integer AND ${line}`;
	}), sql` UNION ALL `);
	return sql`WITH guard AS (
		${guard}
	), games AS MATERIALIZED (
		SELECT game_pk, game_type, status_code, home_team_id, away_team_id FROM player_facts_games
		WHERE season = ${w.season} AND EXISTS (SELECT 1 FROM guard)
	), team_games AS (
		SELECT coalesce(max(played), 0) AS n FROM (
			SELECT t.team, count(*) AS played FROM games g CROSS JOIN LATERAL (VALUES (g.home_team_id), (g.away_team_id)) t(team)
			WHERE g.game_type = 'R' AND g.status_code = ANY(${finals}) AND t.team IS NOT NULL GROUP BY t.team
		) c
	), totals AS MATERIALIZED (
		SELECT f.player_id, f.role, ${totals}
		FROM games g CROSS JOIN LATERAL (SELECT * FROM player_game_facts f WHERE f.game_pk = g.game_pk AND f.season = ${w.season} OFFSET 0) f
		GROUP BY f.player_id, f.role
	), candidates AS (
		${candidates}
	), ranked AS MATERIALIZED (
		SELECT player_id, metric, value, percentile FROM (
			SELECT player_id, metric, value, count(*) OVER (PARTITION BY metric) AS pool,
				GREATEST(1, round(100 * (percent_rank() OVER (PARTITION BY metric ORDER BY CASE WHEN lower_better THEN -value ELSE value END))::numeric)) AS percentile
			FROM candidates
		) r WHERE pool > 1
	), upserted AS (
		INSERT INTO player_percentiles (season, person_id, metric, value, percentile)
		SELECT ${w.season}, player_id, metric, value, percentile::integer FROM ranked
		ON CONFLICT (season, person_id, metric) DO UPDATE SET value = excluded.value, percentile = excluded.percentile
		WHERE (player_percentiles.value, player_percentiles.percentile) IS DISTINCT FROM (excluded.value, excluded.percentile)
		RETURNING 1
	), removed AS (
		DELETE FROM player_percentiles p WHERE p.season = ${w.season} AND EXISTS (SELECT 1 FROM guard)
			AND NOT EXISTS (SELECT 1 FROM ranked r WHERE r.player_id = p.person_id AND r.metric = p.metric)
		RETURNING 1
	)
	SELECT (SELECT count(*) FROM guard)::integer AS won, (SELECT count(*) FROM upserted)::integer AS rows, (SELECT count(*) FROM removed)::integer AS removed`;
}

/**
 * The ranking step's check (statement 1, S237 AC 3), exported for the cost test: the newest season with player facts
 * (`max(season)` on `player_game_facts`' season index, one row at any size, never `DISTINCT season`, which reads the
 * table) and the state rows of `year` and the year before by key.
 */
export function playerPercentileCheckStatement(year: number): SQL
{
	return sql`SELECT (SELECT max(season) FROM player_game_facts) AS newest_season,
		(SELECT coalesce(jsonb_agg(jsonb_build_object('season', r.season, 'watermark', r.watermark, 'rankedAt', r.ranked_at) ORDER BY r.season), '[]'::jsonb)
			FROM player_percentile_rankings r WHERE r.season IN (${year - 1}, ${year})) AS states`;
}

/** The route's read of the newest ranked season (S237 AC 6), exported for the cost test: `max(season)` on the primary key, one row at any size. */
export function playerPercentileNewestSeasonStatement(): SQL
{
	return sql`SELECT max(season) AS season FROM player_percentiles`;
}

/** BT's own percentile rankings in Postgres (S237): the check, the one-statement ranking and the route's keyed reads. */
export class PostgresPlayerPercentileRepository implements PlayerPercentileRepository
{
	constructor(private readonly db: PostgresDb) {}

	async check(year: number): Promise<PlayerPercentileCheckReading>
	{
		const { rows } = await this.db.execute(playerPercentileCheckStatement(year)) as unknown as { rows: Record<string, unknown>[] };
		const row = rows[0]!;
		return {
			newestFactsSeason: row.newest_season === null ? null : Number(row.newest_season),
			states: parsedJson<PlayerPercentileState[]>(row.states).map((state) => ({
				season: Number(state.season),
				watermark: state.watermark,
				rankedAt: state.rankedAt,
			})),
		};
	}

	async rank(write: PlayerPercentileRankWrite): Promise<PlayerPercentileRankResult>
	{
		const { rows } = await this.db.execute(playerPercentileRankStatement(write)) as unknown as { rows: Record<string, unknown>[] };
		const row = rows[0]!;
		return {
			written: Number(row.won) > 0,
			rows: Number(row.rows),
			removed: Number(row.removed),
		};
	}

	async newestSeason(): Promise<number | null>
	{
		const { rows } = await this.db.execute(playerPercentileNewestSeasonStatement()) as unknown as { rows: { season: number | null }[] };
		return rows[0]?.season == null ? null : Number(rows[0].season);
	}

	async percentilesOf(season: number, personIds: readonly number[]): Promise<PlayerPercentileRow[]>
	{
		// An id past PERSON_ID_MAX can't be stored, and Postgres fails a read naming one: it is left out, never queried.
		const wanted = [...new Set(personIds)].filter((id) => Number.isInteger(id) && id > 0 && id <= PERSON_ID_MAX);
		if (wanted.length === 0) return [];
		const found = await this.db.select().from(playerPercentiles)
			.where(and(eq(playerPercentiles.season, season), inArray(playerPercentiles.personId, wanted)))
			.orderBy(asc(playerPercentiles.personId), sql`${playerPercentiles.metric} COLLATE "C"`);
		return found.map((row) => ({
			season: row.season,
			personId: row.personId,
			metric: row.metric,
			value: Number(row.value),
			percentile: row.percentile,
		}));
	}

	async state(season: number): Promise<PlayerPercentileState | null>
	{
		const [row] = await this.db.select().from(playerPercentileRankings).where(eq(playerPercentileRankings.season, season));
		return row ? {
			season: row.season,
			watermark: row.watermark,
			rankedAt: row.rankedAt,
		} : null;
	}
}

/** A `patreon_members` row as the adapter reads it back, as the port's row. */
function patreonSnapshotRow(row: typeof patreonMembers.$inferSelect): PatreonSnapshotRow
{
	return {
		patreonUserId: row.patreonUserId,
		tiers: row.tiers,
		patronStatus: row.patronStatus,
		campaignLifetimeSupportCents: row.campaignLifetimeSupportCents,
		pledgeRelationshipStart: row.pledgeRelationshipStart,
		readAt: row.readAt,
	};
}

/**
 * `patreon_members` and `patreon_snapshot` (S298 AC 4–6): the Patreon members snapshot. Each method is one statement:
 * a page's members are one upsert that keeps each row's first `read_at`; `take` is one `DELETE … RETURNING`, so S259
 * can take a row inside its claim's transaction; the age-out is one delete by the read-time index; the progress row
 * is made by its first write (`INSERT … ON CONFLICT (id) DO UPDATE`). A refusal is stored with the fingerprint of the
 * credentials it refused, and a page or the completion clears it, so a corrected token reads again.
 */
export class PostgresPatreonSnapshotRepository implements PatreonSnapshotRepository
{
	constructor(private readonly db: PostgresDb) {}

	async upsertMembers(members: readonly PatreonSnapshotMember[], readAt: string): Promise<void>
	{
		if (members.length === 0) return;
		// One row per member: a page never names a member twice, but two rows for one key in one upsert would fail it.
		const unique = [...new Map(members.map((member) => [member.patreonUserId, member])).values()];
		await this.db.insert(patreonMembers).values(unique.map((member) => ({
			patreonUserId: member.patreonUserId,
			tiers: member.tiers,
			patronStatus: member.patronStatus,
			campaignLifetimeSupportCents: member.campaignLifetimeSupportCents,
			pledgeRelationshipStart: member.pledgeRelationshipStart,
			readAt,
		}))).onConflictDoUpdate({
			target: patreonMembers.patreonUserId,
			// `read_at` is left out: a row keeps its first read time, so a page read again changes nothing (ADR-022).
			set: {
				tiers: sql`excluded.tiers`,
				patronStatus: sql`excluded.patron_status`,
				campaignLifetimeSupportCents: sql`excluded.campaign_lifetime_support_cents`,
				pledgeRelationshipStart: sql`excluded.pledge_relationship_start`,
			},
		});
	}

	async find(patreonUserId: string): Promise<PatreonSnapshotRow | null>
	{
		const [row] = await this.db.select().from(patreonMembers).where(eq(patreonMembers.patreonUserId, patreonUserId));
		return row ? patreonSnapshotRow(row) : null;
	}

	async take(patreonUserId: string): Promise<PatreonSnapshotRow | null>
	{
		const [row] = await this.db.delete(patreonMembers).where(eq(patreonMembers.patreonUserId, patreonUserId)).returning();
		return row ? patreonSnapshotRow(row) : null;
	}

	async deleteReadBefore(line: string): Promise<number>
	{
		const deleted = await this.db.delete(patreonMembers).where(lt(patreonMembers.readAt, line)).returning({
			patreonUserId: patreonMembers.patreonUserId,
		});
		return deleted.length;
	}

	async progress(): Promise<PatreonSnapshotProgress>
	{
		const [row] = await this.db.select().from(patreonSnapshot).where(eq(patreonSnapshot.id, 1));
		return {
			cursor: row?.cursor ?? null,
			completedAt: row?.completedAt ?? null,
			memberCount: row?.memberCount ?? null,
			notBefore: row?.notBefore ?? null,
			refusedStatus: row?.refusedStatus ?? null,
			refusedFingerprint: row?.refusedFingerprint ?? null,
		};
	}

	async advance(cursor: string): Promise<void>
	{
		await this.db.insert(patreonSnapshot).values({
			id: 1,
			cursor,
		}).onConflictDoUpdate({
			target: patreonSnapshot.id,
			set: {
				cursor,
				notBefore: null,
				refusedStatus: null,
				refusedFingerprint: null,
			},
		});
	}

	async complete(at: string): Promise<number>
	{
		// The count is the rows kept when the last page is written, read in the same statement.
		const count = sql<number>`(SELECT count(*)::integer FROM patreon_members)`;
		const [row] = await this.db.insert(patreonSnapshot).values({
			id: 1,
			completedAt: at,
			memberCount: count,
		}).onConflictDoUpdate({
			target: patreonSnapshot.id,
			set: {
				completedAt: at,
				memberCount: count,
				notBefore: null,
				refusedStatus: null,
				refusedFingerprint: null,
			},
		}).returning({
			memberCount: patreonSnapshot.memberCount,
		});
		return Number(row?.memberCount ?? 0);
	}

	async waitUntil(notBefore: string): Promise<void>
	{
		await this.db.insert(patreonSnapshot).values({
			id: 1,
			notBefore,
		}).onConflictDoUpdate({
			target: patreonSnapshot.id,
			set: {
				notBefore,
			},
		});
	}

	async refuse(status: number, fingerprint: string): Promise<boolean>
	{
		// Stored only where no refusal of these credentials is (`IS DISTINCT FROM`, so a null stored one counts as
		// another): the first refusal under a fingerprint returns its row, a later one none, so it is logged once each.
		const stored = await this.db.insert(patreonSnapshot).values({
			id: 1,
			refusedStatus: status,
			refusedFingerprint: fingerprint,
		}).onConflictDoUpdate({
			target: patreonSnapshot.id,
			set: {
				refusedStatus: status,
				refusedFingerprint: fingerprint,
			},
			setWhere: sql`${patreonSnapshot.refusedFingerprint} IS DISTINCT FROM ${fingerprint}`,
		}).returning({
			id: patreonSnapshot.id,
		});
		return stored.length > 0;
	}
}
