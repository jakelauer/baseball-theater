/**
 * Storage ports (ADR-018): every durable read and write goes through one of
 * these, so the in-memory test doubles and the Postgres adapter (S50) are
 * interchangeable. All of them are held to one shared contract
 * (`functions/src/adapters/repository-contract.ts`, S46): values round-trip as
 * JSON, reads return copies, and an upsert whose `version` is not newer than
 * the stored one is a no-op (ADR-022 apply-if-newer).
 */
import type { ClipViewEvent } from "@bt/domain/clip-views";
import type { ExtrasHeld, ExtrasRepairState } from "@bt/domain/extras-repair";
import type {
	GameStateFields, GameStateRow, StoredScheduleDay,
} from "@bt/domain/game-state";
import type { GameRecheckCandidate } from "@bt/domain/past-finished";
import type { PitchTypeCounts, PlayerGamePitchTypeFacts } from "@bt/domain/pitch-type-facts";
import type { PlayerFactsRole, PlayerGameFacts } from "@bt/domain/player-facts";
import type { ScheduleDayTally } from "@bt/domain/schedule-month";
import type { ScheduleMonthCheck } from "@bt/domain/schedule-refresh";
import type { AccountSettings } from "@bt/domain/settings";
import type { GameProjection } from "@bt/domain/store";
import type { GameSnapshot } from "@bt/domain/types";
import type { ReplayPatchEntry } from "@bt/mlb-api";

/**
 * Stored schedule days (S150 AC 5: `StoredScheduleDay`, no game's status, linescore or live moment, which
 * `GameStateRepository` holds; a postponed or suspended listing keeps its own status as `listingStatus`). Beside each
 * day's document is its `served_base` (S150 AC 6), a counter of this database's own, outside the document so it isn't
 * hashed: the served day's version adds it, so dropping a game from a day never lowers that version. An adapter reads the games' state versions itself, from the same store as
 * `GameStateRepository`.
 */
export interface ScheduleRepository {
	getByDate(date: string): Promise<StoredScheduleDay | null>;
	/** The day and its `served_base` in one read, so the served version is never summed from two different moments. */
	getWithServedBase(date: string): Promise<{ day: StoredScheduleDay;
		servedBase: number; } | null>;
	/**
	 * Writes the day if its version is newer (ADR-022). The same write raises its `served_base` by the state versions,
	 * as stored at that moment, of the games the stored day lists and `day` doesn't, so a stop can never leave one
	 * without the other and no state write in between can make the served version fall.
	 *
	 * S216: reports what it stored, so a caller answers from the day it formed without reading it back: the day's
	 * `served_base` as this write left it (raised or not), or null when the write was refused because another writer
	 * stored this version or a newer one first (then, and only then, the caller reads the stored day).
	 */
	upsert(day: StoredScheduleDay): Promise<number | null>;
	/**
	 * Every stored day from `from` to `to` (both included, `YYYY-MM-DD`) as its game count, its
	 * teams' IDs (S136; each once, ascending), its games' types with whether it has a
	 * regular-season game (S167; one type per game, `null` for an untyped one), the teams of its
	 * regular-season games (`regularSeasonTeamIds`, S191; `null` exactly when `regularSeason` is) and
	 * stamps, in date order, in one read (S124's month view): days nothing stored are left out.
	 */
	listGameCounts(from: string, to: string): Promise<ScheduleDayTally[]>;
	/**
	 * Every recorded schedule month from `from` to `to` (both included, `YYYY-MM`), in month order, in
	 * one read (S194): when BT last checked each against MLB and when a refresh last claimed it. Months
	 * never recorded are left out.
	 */
	listScheduleMonthChecks(from: string, to: string): Promise<ScheduleMonthCheck[]>;
	/**
	 * Records that BT checked `month` against MLB at `checkedAt` (an ISO instant), moving the stored
	 * `checkedAt` only forward: the later of the stored and the given time stays, so a fill that
	 * finishes late never moves it back (S194 AC 1).
	 */
	recordScheduleMonthCheck(month: string, checkedAt: string): Promise<void>;
	/**
	 * Claims `month` for a refresh at `at` (an ISO instant), in one conditional write: it succeeds,
	 * and returns true, only when the month is still due (never checked, or checked at least
	 * `SCHEDULE_MONTH_REFRESH_INTERVAL_MS` before `at`) and is unclaimed or its claim is at least
	 * `SCHEDULE_MONTH_CLAIM_LEASE_MS` older than `at`; otherwise it changes nothing and returns false
	 * (S194 AC 1), so two refreshes racing for a month never both take it, and a month another tick
	 * checked after this one read the records isn't filled twice.
	 */
	claimScheduleMonth(month: string, at: string): Promise<boolean>;
	/**
	 * Moves `month`'s claim forward to `claimedAt` (an ISO instant, possibly in the future), never
	 * back: how a refresh whose fill MLB didn't answer keeps the month from being claimed again for
	 * `SCHEDULE_MONTH_FAILED_LEASE_MS` (S194 review), since a claim holds until `claimedAt` plus the lease.
	 */
	holdScheduleMonth(month: string, claimedAt: string): Promise<void>;
	/**
	 * Every listing of one of `gamePks` by a stored day in `from`..`to` (inclusive), as `{ date, gamePk }`, in date then
	 * gamePk order, in one read (S212): a game postponed or suspended on one day and played on another is listed by both,
	 * and each day's digest shows its clips, so a change to the game purges every one of those days' edge URLs. The
	 * caller bounds the range (the games' seasons), so the read never scans every stored day.
	 */
	listGameListings(gamePks: readonly number[], from: string, to: string): Promise<{ date: string;
		gamePk: number; }[]>;
}

/**
 * One `game_states` row per game (S150 AC 3): the one stored copy of a game's status, linescore and live moment.
 * Only `switchGameState` writes it (the baseball-data copy aside).
 */
export interface GameStateRepository {
	getByPk(gamePk: number): Promise<GameStateRow | null>;
	/** The rows of `gamePks` that exist, in no particular order. */
	getMany(gamePks: readonly number[]): Promise<GameStateRow[]>;
	/**
	 * Writes `rows` (distinct gamePks) in one write and returns the gamePks it took. A row is taken when its state's
	 * version is newer than the stored one (replacing the state, the source and the official date), or when its version
	 * is the same, its state is equal to the stored one (`version` and `lastChangedAt` included) and its feed time is
	 * newer: then only the accepted feed time and the source move (only a feed write carries a feed time, so the row is
	 * then the feed's), never the state, so one version never stands for two states (ADR-022). The accepted feed time
	 * never moves back, and a row with no first pitch never clears a stored one. The row's win-probability line (S161,
	 * `winProbability`) moves with the state: a newer version with a line replaces it, a newer one without keeps the
	 * stored one (a line never clears), and the same version never touches it; a row read back with none leaves the
	 * field out.
	 */
	write(rows: readonly GameStateRow[]): Promise<number[]>;
}

/**
 * Stored game snapshots (`games`), versioned (ADR-022), with the records kept beside each game outside its document: the
 * recent-game re-check's (S212) and, since S260, the mark of a game owing its after-response asks.
 */
export interface GameRepository {
	getByPk(gamePk: number): Promise<GameSnapshot | null>;
	/**
	 * Whether `mediaId` is the `id` of one of the stored game's highlights (S174 AC 4: a clip view counts only for a clip BT
	 * holds), answered without returning the game's document, which a view would otherwise load whole on every start and
	 * finish; false when the game isn't stored.
	 */
	hasHighlight(gamePk: number, mediaId: string): Promise<boolean>;
	/**
	 * The stored snapshots of `gamePks` in one read (S216 AC 2: a day's games read at once, not one query a game), in no
	 * particular order; games not stored are left out.
	 */
	getMany(gamePks: readonly number[]): Promise<GameSnapshot[]>;
	/**
	 * Writes `games` in one write, each only if its version is newer than the stored one (ADR-022), and returns the
	 * gamePks it took (S216 AC 2): a game left out was refused, another writer having stored that version or a newer
	 * one first. Given one gamePk twice, only its newest version is written.
	 */
	upsertMany(games: readonly GameSnapshot[]): Promise<number[]>;
	/**
	 * What `gameStateFromGame` reads of each stored game of `gamePks` (S150 AC 6: a game with no `game_states` row is
	 * served from its snapshot), in one read and without the rest of the document; games not stored are left out.
	 */
	getStateFields(gamePks: readonly number[]): Promise<GameStateFields[]>;
	upsert(game: GameSnapshot): Promise<void>;
	listByDate(date: string): Promise<GameSnapshot[]>;
	/**
	 * The recent-game re-check's one read (S212 AC 5): each stored game whose official date is in `from`..`to`
	 * (inclusive), with its `windowMode`, its served status (its `game_states` row's, else its snapshot's) and its
	 * re-check record (`checkedAt`, `claimedAt`, null when never), in gamePk order, without the rest of the document.
	 */
	listRecheckCandidates(from: string, to: string): Promise<GameRecheckCandidate[]>;
	/**
	 * Claims `gamePk` for a re-check at `at` (an ISO instant) in one conditional write: it succeeds, and returns true,
	 * only when the game is still due (never re-checked, or last re-checked at least `SCHEDULE_MONTH_REFRESH_INTERVAL_MS`
	 * before `at`) and has no claim or one at least `GAME_RECHECK_CLAIM_LEASE_MS` older than `at`, so two isolates
	 * never re-check one game at once.
	 */
	claimGameRecheck(gamePk: number, at: string): Promise<boolean>;
	/** Records that `gamePk` was re-checked against MLB at `checkedAt` (an ISO instant), moving the record forward only. */
	recordGameRecheck(gamePk: number, checkedAt: string): Promise<void>;
	/**
	 * Moves `gamePk`'s re-check claim forward to `claimedAt` (an ISO instant, possibly in the future), never back: how a
	 * re-check MLB didn't answer keeps the game from being claimed again for `GAME_RECHECK_FAILED_HOLD_MS`, since a claim
	 * holds until `claimedAt` plus the lease (as `holdScheduleMonth`, S194).
	 */
	holdGameRecheck(gamePk: number, claimedAt: string): Promise<void>;
	/**
	 * Marks `gamePks` as owing their after-response asks at `at` (an ISO instant), in one statement (S260 AC 2): a digest
	 * sets it before its response for each past, finished game it fetched that owes any, so a game whose follow-up is cut
	 * off is asked once more by the extras repair pass. The mark lives beside the game's document, never in it: setting it
	 * touches neither `version` nor `document`, and the versioned writes (`upsert`, `upsertMany`) never touch it.
	 */
	markLateAsksOwed(gamePks: readonly number[], at: string): Promise<void>;
	/**
	 * Clears the mark of `gamePks` in one statement (S260 AC 2), touching nothing else of their rows, but only where it is
	 * still `at`, the mark its caller set or claimed (S260 review): a game marked again after that (a later digest's mark,
	 * whose follow-up may yet be cut off) keeps its newer mark.
	 */
	clearLateAsksOwed(gamePks: readonly number[], at: string): Promise<void>;
	/**
	 * The marked-game lookup (S260 AC 2), one statement over the marked rows alone, oldest mark first: claims the oldest
	 * game whose mark is at least `LATE_ASKS_CLAIM_LEASE_MS` older than `at` by moving its mark to `at`, and returns its
	 * gamePk, or null when none is. So two racing callers never claim one game, a mark a digest set moments ago waits
	 * for that digest's own after-response work, and a claim whose clear never comes lapses after the lease.
	 */
	claimLateAsksOwed(at: string): Promise<number | null>;
}

/** The extras repair walk's position (S260 AC 4): before which game it goes on, null before it starts, and its state. */
export type ExtrasRepairCursor = {
	/** The walk goes on with games before this official date and gamePk (both null: from the cutoff, inclusive). */
	beforeDate: string | null;
	beforeGamePk: number | null;
	state: ExtrasRepairState;
};

/**
 * The extras repair pass's cursor (S260 AC 4): one row of its own, read and claimed together with the next games to look
 * at, then moved, so a tick costs two statements here and two ticks never walk the same games.
 */
export interface ExtrasRepairRepository {
	/**
	 * One statement: claims the walk until `until` (an ISO instant) when it hasn't ended and no claim holds at `now`, and
	 * returns its cursor with up to `limit` stored games whose official date is at or before `cutoff` and which come before
	 * the cursor, newest first (official date, then gamePk, descending), each as `ExtrasHeld` (never its document). Null
	 * when the walk has ended or another tick holds it.
	 */
	claimAndScan(now: string, until: string, cutoff: string, limit: number): Promise<{ cursor: ExtrasRepairCursor;
		games: ExtrasHeld[]; } | null>;
	/**
	 * One statement: moves the cursor to `cursor`, ends the walk when `done`, and frees the claim, only while the claim
	 * taken until `until` still holds. False when it no longer does (it lapsed and another tick took the walk).
	 */
	move(until: string, cursor: ExtrasRepairCursor, done: boolean): Promise<boolean>;
}

/** The five projected store documents per game; versioned by `header.version`. */
export interface GameProjectionRepository {
	upsert(projection: GameProjection): Promise<void>;
	/**
	 * Writes `projections` in one write, each only if its `header.version` is newer than the stored one (ADR-022), and
	 * returns the gamePks it took (S216 AC 2); one left out was refused by a newer stored version. Given one gamePk
	 * twice, only its newest version is written.
	 */
	upsertMany(projections: readonly GameProjection[]): Promise<number[]>;
	getByPk(gamePk: number): Promise<GameProjection | null>;
}

/**
 * One game's replay: a pointer to the base feed timecode plus the ordered,
 * idle-collapsed patch sequence that walks it to the final state. The base feed
 * bytes are not stored here — the reconstructor is handed them separately.
 */
export interface ReplayArtifact {
	gamePk: number;
	/** The timecode the patch chain roots at (`timestamps[0]`). */
	baseTimecode: string;
	/** End timecode of each retained patch, in order. */
	timecodes: string[];
	/** Retained (non-empty-diff) patches, oldest first. */
	patches: ReplayPatchEntry[];
	/**
	 * ADR-022 version: the number of retained patches. A capture that walked
	 * further along the game is newer; re-capturing the same walk is a no-op.
	 */
	version: number;
}

export interface ReplayArtifactRepository {
	upsert(artifact: ReplayArtifact): Promise<void>;
	getByPk(gamePk: number): Promise<ReplayArtifact | null>;
}

/**
 * A ballpark's field drawing as BT keeps it (S105), one per MLB venue id: Baseball Savant's SVG after
 * `sanitizeFieldSvg`, or null when Savant had none for the venue (or the call failed, or its answer was
 * refused), so a venue is asked once rather than on every game there (`keepVenueFields`).
 */
export interface VenueField {
	venueId: number;
	/** The sanitized SVG; null when BT asked and got no drawing. */
	svg: string | null;
	/** ISO time BT asked Savant: the row's version (ADR-022), and when a missing drawing may be asked again. */
	fetchedAt: string;
}

/** The field drawings BT keeps by venue (S105). */
export interface VenueFieldRepository {
	get(venueId: number): Promise<VenueField | null>;
	/**
	 * Stores `field` unless the stored row was fetched at the same time or later (ADR-022: newer only), or the stored row
	 * holds a drawing and `field` holds none: a later ask that failed never takes a kept drawing away. A later null
	 * still replaces a null, so the retry clock moves on.
	 */
	upsert(field: VenueField): Promise<void>;
}

/**
 * One clip engagement count (S174): how many times, on one UTC day, a clip of one game was started or watched to the end
 * from one place in that game's ranked Videos list. Its key is every field but `count`; nothing in it says who watched
 * (no user, session, address, device, browser or time finer than the day).
 */
export interface ClipEngagementRow {
	/** The clip's MLB media id (`MediaHighlight.id`). */
	mediaId: string;
	gamePk: number;
	/** The UTC calendar day the server took the request on, `YYYY-MM-DD` (`clipViewDay`). */
	viewDay: string;
	event: ClipViewEvent;
	/** The clip's 1-based place in the game's ranked Videos list, or 0 when it was opened directly (0–100). */
	shownPosition: number;
	count: number;
}

/**
 * The anonymous daily counts of clips started and finished (S174): what the clip-view route adds to and what S185's
 * training reads (`pnpm clips:engagement-export`). Personal data it holds none (ADR-028's manifest labels it `none`).
 */
export interface ClipEngagementRepository {
	/**
	 * Adds one to the count of the row keyed by these five values, making it at 1 when there is none. Atomic: two calls for
	 * one key at once end at 2, never 1.
	 */
	record(mediaId: string, gamePk: number, viewDay: string, event: ClipViewEvent, shownPosition: number): Promise<void>;
	/** Every row of the game's clips, over every day, ordered by day, media id, event and shown position. */
	countsFor(gamePk: number): Promise<ClipEngagementRow[]>;
	/** Every row whose `viewDay` is from `fromDay` to `toDay` inclusive (`YYYY-MM-DD`), ordered by day, game, media id, event and shown position. */
	exportRange(fromDay: string, toDay: string): Promise<ClipEngagementRow[]>;
}

/**
 * Each user's settings document (ADR-027), keyed by BT `uid`. Apply-if-newer
 * on `version` like every other store (ADR-022). Personal data (ADR-028's
 * `BT database: settings`): it also exports and deletes one user's document.
 */
export interface SettingsRepository {
	get(uid: string): Promise<AccountSettings | null>;
	upsert(uid: string, settings: AccountSettings): Promise<void>;
	/** The user's settings for their data download; null when they never saved any. */
	exportFor(uid: string): Promise<AccountSettings | null>;
	/** Removes the user's settings; a no-op when there are none. */
	deleteFor(uid: string): Promise<void>;
}

/**
 * A game's state record in BT's player facts (S233 AC 4): what the player-facts step last recorded about it. Every
 * instant is an ISO string a writer formats with `toISOString`, so text order is time order; the stores refuse any
 * other text (Postgres by a CHECK on each instant column).
 */
export type PlayerFactsGameRecord = {
	gamePk: number;
	/** The calendar year of its official date. */
	season: number;
	officialDate: string;
	/** MLB's game type as recorded (`factsGameType`): `R` is extracted; null while unknown, or before its first record. */
	gameType: string | null;
	/** From the snapshot when its facts were extracted; from its schedule day's listing when recorded without them. */
	homeTeamId: number | null;
	awayTeamId: number | null;
	/** The game's `codedGameState` when it was recorded (a final code). */
	statusCode: string | null;
	/** The game's stored version its facts were extracted (or its type recorded) at; null before its first record. */
	extractedVersion: number | null;
	/** `PLAYER_FACTS_EXTRACTOR_VERSION` at that record; null before its first. */
	extractorVersion: number | null;
	/**
	 * When its facts last changed: a write whose facts rows or results by pitch type differ from the stored ones (a row
	 * added, removed or with another value), or that files stored rows under another season or date (S230 review). A
	 * re-extraction that comes out equal, and a record written without facts over none (a game not regular season, or an
	 * unknown type's daily retry), leave it, so it is null until the game has held facts, and the batch gate's watermark
	 * moves only when the facts really change.
	 */
	extractedAt: string | null;
	/** When a run claimed it; cleared when that run finishes or fails it. A claim holds for its lease. */
	claimedAt: string | null;
	/** When it last failed, or was recorded with an unknown type: it rests from then (`PLAYER_FACTS_RETRY_MS`, a day for an unknown type). */
	triedAt: string | null;
};

/** One game's write (S233 AC 4): its record, its facts and (S230 AC 2) its results by pitch type, replaced together. */
export type PlayerFactsWrite = {
	gamePk: number;
	season: number;
	officialDate: string;
	gameType: string | null;
	homeTeamId: number | null;
	awayTeamId: number | null;
	statusCode: string;
	/** The game's stored version the facts come from. */
	version: number;
	extractorVersion: number;
	at: string;
	/** Rows to store; none for a game that isn't extracted (not regular season, or of unknown type). */
	facts: readonly PlayerGameFacts[];
	/**
	 * The game's results by pitch type (S230 AC 2: `playerGamePitchTypeFacts`), replaced in the same statement as `facts`
	 * and the record, all or none; none whenever `facts` is none.
	 */
	pitchTypeFacts: readonly PlayerGamePitchTypeFacts[];
	/** Set `triedAt` to `at` (an unknown type, retried a day later); otherwise it is cleared. */
	rest: boolean;
};

/** The sweep's cursor (S233 AC 5): one row. */
export type PlayerFactsSweep = {
	/** The date the sweep has reached; null when a pass starts afresh at the lookback edge. */
	sweepDate: string | null;
	passExtractorVersion: number;
	passesFinished: number;
	passStartedAt: string;
	restUntil: string | null;
};

/** What the due statement is told (S233 AC 5): every rule's inputs, computed by the step from the clock and its constants. */
export type PlayerFactsDueQuery = {
	at: string;
	/** The recent window, inclusive: the last `PLAYER_FACTS_LOOKBACK_DAYS` dates through today. */
	recentFrom: string;
	recentTo: string;
	/** The sweep's first date in a pass: the day before `recentFrom`. */
	sweepEdge: string;
	/** January 1 of the year before today's: no game before it is a candidate, and the sweep's pass ends there. */
	seasonFloor: string;
	/** `FINAL_STATUS_CODES`. */
	finalCodes: readonly string[];
	extractorVersion: number;
	/** At most this many games are claimed. */
	limit: number;
	/** A claim made after this still holds. */
	leaseAfter: string;
	/** A game tried after this rests. */
	retryAfter: string;
	/** An unknown-type game tried at or before this is due again. */
	unknownRetryBefore: string;
	/** When a pass ends, the cursor rests until this. */
	restUntil: string;
};

/**
 * A game the due statement claimed, with its schedule day's listings (null when no day is stored), so its type and,
 * for a record written without its document, its teams need no second read. The statement never reads the game's
 * document (S233 AC 5): only a regular-season game's document is read, by the step, to extract it.
 */
export type PlayerFactsClaimedGame = {
	gamePk: number;
	officialDate: string;
	/** The game's stored version when claimed: what a record written without reading its document is at. */
	version: number;
	statusCode: string;
	/** The type its record holds, when it was recorded before; null when unknown or new. */
	recordedType: string | null;
	/** Each listed game's id, MLB game type and team ids, as the stored day holds them (`factsGameType`, `factsGameTeams` read them). */
	dayGames: { gamePk: unknown;
		gameType: unknown;
		homeTeamId: unknown;
		awayTeamId: unknown; }[] | null;
};

/** What the due statement did: the games it claimed (from the recent dates, or the sweep's date) and whether it moved the sweep's date back (or ended its pass). */
export type PlayerFactsClaim = {
	from: "recent" | "sweep" | "none";
	games: PlayerFactsClaimedGame[];
	sweepMoved: boolean;
};

/** What the batch gate reads (S233 AC 7), in one statement. */
export type PlayerFactsGateReading = {
	/** The season's newest `extractedAt` (when a game's facts last changed), or null when nothing of it is extracted. */
	newestExtractedAt: string | null;
	/** Whether a game of the season is claimed inside its lease. */
	claimed: boolean;
	/** The sweep's finished passes at its current extractor version (0 when it has no row). */
	passesFinished: number;
	passExtractorVersion: number | null;
};

/**
 * BT's own per-player game facts (S233 AC 4): a row per player, role and game in `player_game_facts`, a state record per
 * game in `player_facts_games`, and the sweep's cursor. Read and written only by the cron's player-facts step, the seed
 * and the daily batches' gate.
 */
export interface PlayerFactsRepository {
	/**
	 * The due-and-claim statement (S233 AC 5), one statement whatever is due: the recent dates' due final games first; when
	 * none, the sweep's date's (after starting a new pass when the extractor version rose); claims at most `limit` of
	 * them (two racing runs never take one game); and, claiming fewer than `limit` from the sweep, moves its date one back
	 * by compare-and-set, or ends its pass at the season floor.
	 */
	claimDueGames(query: PlayerFactsDueQuery): Promise<PlayerFactsClaim>;
	/**
	 * Replaces the game's facts and writes its record in one statement, only when `version` is newer than its
	 * `extractedVersion`, its `extractorVersion` is below `extractorVersion`, or it was recorded with an unknown type at
	 * no newer version (ADR-022); clears its claim. All of it or none. True when written. `extractedAt` moves only when the
	 * stored rows change, and rows equal to the stored ones are left as they are.
	 */
	replaceGameFacts(write: PlayerFactsWrite): Promise<boolean>;
	/**
	 * Records a failed extraction (a document that couldn't be read or extracted, or a write the database refused):
	 * `triedAt` set, the claim cleared, the old facts kept. `gameType` is the type the run resolved: a record still
	 * holding no type (an unknown type's record, or a new one) takes it, and when it does, an unknown type's record
	 * forgets the versions it was recorded at (it held no facts), so it is a game of that type not yet extracted and rests
	 * `PLAYER_FACTS_RETRY_MS` like any failure, not an unknown type's day. Otherwise its type and versions are kept.
	 */
	failGame(gamePk: number, at: string, gameType: string | null): Promise<void>;
	/** Records a finished sweep pass at `extractorVersion` (the seed, which extracts every game itself). */
	finishPass(extractorVersion: number, at: string): Promise<void>;
	/** The batch gate's one statement (S233 AC 7) for `season`: claims made after `leaseAfter` hold it. */
	gateReading(season: number, leaseAfter: string): Promise<PlayerFactsGateReading>;
	/** A game's record, or null. */
	gameRecord(gamePk: number): Promise<PlayerFactsGameRecord | null>;
	/** A game's stored facts, in no order. */
	factsOf(gamePk: number): Promise<PlayerGameFacts[]>;
	/** A game's stored results by pitch type (S230 AC 2), in no order. */
	pitchTypeFactsOf(gamePk: number): Promise<PlayerGamePitchTypeFacts[]>;
	/** The sweep's cursor, or null before the first run. */
	sweep(): Promise<PlayerFactsSweep | null>;
}

/** Which of a season's results-by-pitch-type state rows (S230 AC 4): the current season's per-game totals, or an earlier season's full totals. */
export type PitchTypeAggregationKind = "current" | "earlier";

/**
 * A season's state row for its results by pitch type (S230 AC 4, `player_pitch_type_aggregations`): the facts
 * watermark its last run read (the season's newest `extractedAt` then; it moves with each run), when the pass last
 * reached its span's end (or the season's first run), the resume date of a pass not yet through, when the row was last
 * written, and, for `current`, the today step's watermark and date. Every instant is a `toISOString` one (a CHECK in
 * Postgres), so text order is time order.
 */
export type PitchTypeAggregationState = {
	season: number;
	kind: PitchTypeAggregationKind;
	watermark: string;
	/** When the pass last reached its span's end (today, or a season's last day), or the season's first run: the gate's day counts from it. */
	ranAt: string;
	/** `current` only: the first date a pass not yet through goes on from at the next run; null when no pass is unfinished. */
	resumeDate: string | null;
	/** When any write last set the row: every write sets it, and every compare-and-set matches it, so of two writes built from one read only the first changes anything. */
	writtenAt: string;
	/** `current` only: the facts watermark the today step (or the daily pass) last rewrote today's rows at; null for `earlier`. */
	todayWatermark: string | null;
	/** `current` only: the date it rewrote them for; null for `earlier`. */
	todayDate: string | null;
};

/** What the cron step's check is told (S230 AC 4): MLB's today, its year, and the claim lease's start. */
export type PitchTypeCheckQuery = {
	/** `mlbToday`. */
	today: string;
	/** `today`'s year: the candidate seasons are it and the year before (S233's window). */
	year: number;
	/** A claim made after this still holds. */
	leaseAfter: string;
};

/**
 * What the check (statement 1, S230 AC 4) read, in one statement: which season the facts serve (`servedSeason` over
 * the newest season with pitch-type facts), both candidate seasons' state rows by key, S233's sweep cursor, each
 * candidate season's newest `extractedAt` (the watermark a write then uses), and whether today's rows of `year` need
 * the today step (read through `PITCH_TYPE_TOTALS_GAMES`).
 */
export type PitchTypeCheckReading = {
	/** The newest season holding pitch-type facts, or null when none is stored. */
	newestFactsSeason: number | null;
	/** The state rows of `year` and the year before (up to four: each season's `current` and `earlier`). */
	states: PitchTypeAggregationState[];
	passesFinished: number;
	passExtractorVersion: number | null;
	/** Each candidate season's newest `extractedAt` (season → instant or null). */
	newestExtractedAt: Record<number, string | null>;
	/**
	 * For season `year`: a kept game dated today with no row dated today (none, or one for another date), a row dated
	 * today whose game left the set, or (when today lists a kept game) a game of the season dated yesterday extracted
	 * after the `current` state row's today watermark (a change to an older game waits for the daily pass). False when
	 * `year` has no state row.
	 */
	todayDue: boolean;
};

/** One player's counts with one pitch type in one role, as a game's totals or a season's hold them. */
export type PitchTypeEntry = PitchTypeCounts & {
	role: PlayerFactsRole;
	pitchType: string;
};

/** One player's entries in a game's totals or a season's: every key (role, pitch type) the player has; none before his first game. */
export type PitchTypePlayerTotals = {
	playerId: number;
	entries: PitchTypeEntry[];
};

/**
 * One write of the cron step (statement 3, S230 AC 3–4): one run of the daily pass (every kept game's row from the
 * earliest date changed since the state row's watermark, or its resume date, for at most `PITCH_TYPE_PASS_MAX_DATES`
 * dates toward today or the season's last day; the earlier season's totals when due; the other seasons' per-game rows,
 * the seasons before the window's totals and state rows and a batch of their facts deleted) or the today step (today's
 * rows only).
 */
export type PitchTypeWrite = {
	kind: "daily" | "today";
	/** The current season (`servedSeason`). */
	season: number;
	/** `mlbToday`'s year: the seasons before the year before it are deleted. */
	year: number;
	today: string;
	/** When it runs: the state row's `writtenAt` (and `ranAt` when the pass ends or first runs) and `computedAt` of each row whose numbers it changes. */
	at: string;
	/** The current season's newest `extractedAt` as the check read it. */
	watermark: string;
	/** A game of the season claimed after this holds the write back. */
	leaseAfter: string;
	/** The `current` state row as the check read it (compare-and-set); null for the season's first run (insert). */
	read: PitchTypeAggregationState | null;
	/** The daily pass only: the earlier season's totals to write (its newest `extractedAt` and state row as read), or null. */
	earlier: {
		season: number;
		watermark: string;
		read: PitchTypeAggregationState | null;
	} | null;
};

/** What a write did: whether its state row was won, the dates it rewrote, whether that ended the pass, and its rows written and deleted. */
export type PitchTypeWriteResult = {
	written: boolean;
	/** The first date whose rows it rewrote; null when it didn't write. */
	from: string | null;
	/** The last date whose rows it rewrote; null when it didn't write. */
	to: string | null;
	/** Whether the run reached its span's end (today, or the season's last day), so no resume date is left; false when it didn't write. */
	complete: boolean;
	/** Rows upserted (each covered game's). */
	rows: number;
	/** Of them, rows whose date or totals changed (their `computedAt` set to this run's). */
	changed: number;
	/** Rows of the covered dates whose game left the set. */
	moved: number;
	/** The daily pass: the other seasons' per-game rows. */
	otherSeasons: number;
	/** The daily pass: the earlier season's totals rows written and deleted. */
	earlierRows: number;
	earlierRemoved: number;
	/** The daily pass: rows of seasons before the year before `year` deleted (a batch of facts, their totals and state rows). */
	retired: number;
};

/** A game's row in `game_pitch_type_totals` (S230 AC 3). */
export type PitchTypeGameTotals = {
	gamePk: number;
	season: number;
	/** The official date it was computed for: the totals count the player's games before it. */
	officialDate: string;
	/** The facts watermark it was last computed at (every rewrite moves it). */
	watermark: string;
	/** When its numbers last changed: a rewrite that leaves its date and totals equal keeps it. */
	computedAt: string;
	players: PitchTypePlayerTotals[];
};

/** What the pitch-types route reads about a game (S230 AC 6), in one statement. */
export type PitchTypeGameReading = {
	/** The game's shared state row's official date, or null when BT holds no state row for it. */
	stateDate: string | null;
	/** The game's player-facts record, or null. */
	record: {
		season: number;
		officialDate: string;
		gameType: string | null;
		/** Whether its results by pitch type are stored. */
		extracted: boolean;
		/** When its facts last changed (`PlayerFactsGameRecord.extractedAt`). */
		extractedAt: string | null;
	} | null;
	/** Whether the record's season has its full totals written (its `earlier` state row exists): `full-season` waits for it. */
	earlierTotals: boolean;
	/** The game's own listing's type on its stored schedule day, as `factsGameType` reads it; null when unknown. */
	listedType: string | null;
	/** Its row in `game_pitch_type_totals`, or null. */
	totals: PitchTypeGameTotals | null;
	/** The newest season with pitch-type facts (`servedSeason`'s input), or null. */
	newestFactsSeason: number | null;
};

/**
 * BT's results by pitch type kept from the stored facts (S230 AC 3–6): one row a game in `game_pitch_type_totals` (the
 * current season's totals before each game), an earlier season's full totals in `player_pitch_type_results`, and their
 * state rows in `player_pitch_type_aggregations`. Written only by the cron's pitch-type-results step and the seed; read
 * by the pitch-types route.
 */
export interface PitchTypeResultsRepository {
	/** The check (statement 1, S230 AC 4): one statement, keyed and index reads only. */
	check(query: PitchTypeCheckQuery): Promise<PitchTypeCheckReading>;
	/**
	 * Statement 3 (S230 AC 3–4): the daily pass or the today step, one statement, written only when its state row's
	 * compare-and-set (or first insert) wins and no game of the season is claimed inside its lease; a per-game row is
	 * overwritten only from a watermark at least as new (ADR-022).
	 */
	write(write: PitchTypeWrite): Promise<PitchTypeWriteResult>;
	/** The route's read of a game (S230 AC 6). */
	gameReading(gamePk: number): Promise<PitchTypeGameReading>;
	/** An earlier season's totals for the players with pitch-type facts in `gamePk` (S230 AC 6, `full-season`), every such player listed. */
	seasonTotals(season: number, gamePk: number): Promise<PitchTypePlayerTotals[]>;
	/** A state row, or null. */
	state(season: number, kind: PitchTypeAggregationKind): Promise<PitchTypeAggregationState | null>;
	/** A game's row, or null. */
	gameTotals(gamePk: number): Promise<PitchTypeGameTotals | null>;
}

/** A season's ranking state (S237 AC 2–3, `player_percentile_rankings`): the facts watermark it last ranked, and when (ISO instants). */
export type PlayerPercentileState = {
	season: number;
	watermark: string;
	rankedAt: string;
};

/**
 * What the ranking step's check (statement 1, S237 AC 3) reads in one statement: the newest season with player facts
 * (`max(season)` on `player_game_facts`' season index, `servedSeason`'s input) and the state rows of `year` and the year
 * before, by key.
 */
export type PlayerPercentileCheckReading = {
	newestFactsSeason: number | null;
	states: PlayerPercentileState[];
};

/** One ranking (S237 AC 2): the season, the watermark the gate answered, when it runs, and the state row as the check read it (null: the season's first). */
export type PlayerPercentileRankWrite = {
	season: number;
	watermark: string;
	at: string;
	read: PlayerPercentileState | null;
};

/** What a ranking did: whether it won its state row, the rows it upserted (changed or new) and the season's rows it deleted. */
export type PlayerPercentileRankResult = {
	written: boolean;
	rows: number;
	removed: number;
};

/** One stored percentile (S237 AC 2): BT's value of the metric (a `PERCENTILE_METRICS` id) and its percentile, 1 to 100. */
export type PlayerPercentileRow = {
	season: number;
	personId: number;
	metric: string;
	value: number;
	percentile: number;
};

/**
 * BT's own percentile rankings (S237): a season's rows in `player_percentiles`, replaced together with its state row in
 * `player_percentile_rankings` by one ranking, or not at all. Written only by the cron's ranking step and the seed; read by
 * the percentiles route, which never ranks.
 */
export interface PlayerPercentileRepository {
	/** The check (statement 1, S237 AC 3) for `year` (`mlbToday`'s year): keyed and index reads only. */
	check(year: number): Promise<PlayerPercentileCheckReading>;
	/**
	 * The ranking (S237 AC 2), one statement: written only when its state row's compare-and-set on `read` (or, for a
	 * season's first, its insert) wins; then the season's rows are the new ranking's, upserted, and the keys it no longer
	 * holds deleted.
	 */
	rank(write: PlayerPercentileRankWrite): Promise<PlayerPercentileRankResult>;
	/** The newest season with a stored percentile (`max(season)` on the primary key), or null: `servedSeason`'s input for the route. */
	newestSeason(): Promise<number | null>;
	/** `season`'s rows for `personIds` (each id once; an id past `PERSON_ID_MAX` is left out, never queried), by person id then metric. */
	percentilesOf(season: number, personIds: readonly number[]): Promise<PlayerPercentileRow[]>;
	/** A season's state row, or null. */
	state(season: number): Promise<PlayerPercentileState | null>;
}
