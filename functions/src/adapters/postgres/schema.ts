/**
 * BT's Postgres schema (ADR-018; S50, Drizzle per the owner, 2026-10-18). Typed tables for
 * what BT owns about people (users, identity links, entitlements, account settings, the
 * deletion log) and for the keys and versions of what it stores about games; each MLB-derived
 * document (a schedule day, a game snapshot, a projection, a replay artifact) is one JSONB
 * column beside its key and `version`, which every write compares (ADR-022). A GIN index on
 * the game document serves queries into it (S5's highlight search, when it lands).
 *
 * Times stay ISO strings in `text` columns: the ports hand them over as strings and the
 * storage contract (S46) reads back exactly what was written. Migrations are generated from
 * this file by `drizzle-kit` (`drizzle.config.ts`) and committed under `migrations/`.
 */
import type {
	AccountSettings, AiCallMode, AiFactPack, AiRoundKind, AiUsage, AiVerdict,
	ClipViewEvent, ExtrasRepairState, GameProjection, GameSnapshot, GameState, PatreonSnapshotTier, PatronTier, ScoreboardWinProbability,
	StoredScheduleDay,
} from "@bt/domain";
import type { ReplayArtifact } from "@bt/ports";
import { sql } from "drizzle-orm";
import {
	bigint, boolean, check, doublePrecision, index, integer, jsonb, pgSequence, pgTable, primaryKey, serial, text, uniqueIndex,
} from "drizzle-orm/pg-core";

/**
 * One schedule day per date (`ScheduleRepository`). Its games carry no status, linescore or live moment, which
 * `game_states` holds (S150; days stored before it still have them in the document, and readers ignore them).
 * `served_base` is outside the document, so it isn't hashed: the served day's version adds it, and a refresh that
 * drops a game from the day raises it by that game's state version in the same write (S150 AC 6).
 */
export const scheduleDays = pgTable("schedule_days", {
	date: text("date").primaryKey(),
	version: integer("version").notNull(),
	servedBase: integer("served_base").notNull().default(0),
	document: jsonb("document").$type<StoredScheduleDay>().notNull(),
});

/**
 * One record per schedule month (`ScheduleRepository`'s month checks, S194): when BT last checked the
 * month against MLB, and when a refresh last claimed it, or the time a failed fill holds it until
 * (`holdScheduleMonth`), each an ISO instant or null; a claim holds until `claimed_at` plus the lease. The adapter
 * compares them as `timestamptz` (casting the text), so how a writer formats the instant can't
 * reorder them.
 */
export const scheduleMonths = pgTable("schedule_months", {
	month: text("month").primaryKey(),
	checkedAt: text("checked_at"),
	claimedAt: text("claimed_at"),
}, (t) => [
	// A month is `YYYY-MM`, so a caller's typo can't leave a record the refresh never reads.
	check("schedule_months_month_format", sql`${t.month} ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'`),
]);

/**
 * One game's shared state per game (`GameStateRepository`, S150 AC 3): the source that wrote it (`feed` or
 * `schedule`, held to those two by a CHECK), the newest feed time it accepted (null until the feed writes), the
 * official date and first pitch the switch reads, the `GameState`, and the game's win-probability line (S161).
 */
export const gameStates = pgTable("game_states", {
	gamePk: integer("game_pk").primaryKey(),
	version: integer("version").notNull(),
	source: text("source").notNull(),
	feedTime: text("feed_time"),
	officialDate: text("official_date").notNull(),
	startTime: text("start_time"),
	document: jsonb("document").$type<GameState>().notNull(),
	// S161: the game's scoreboard win-probability line (`ScoreboardWinProbability`), null until a feed write with play
	// metrics sets one; kept outside the document, as feed-only data the switch never guards.
	winProbability: jsonb("win_probability").$type<ScoreboardWinProbability>(),
}, (table) => [check("game_states_source_check", sql`${table.source} IN ('feed', 'schedule')`)]);

/**
 * One record per game the cron re-checks (`GameRepository`'s re-check record, S212 AC 5): when BT last re-checked the
 * game's full detail against MLB, and when a re-check last claimed it, each an ISO instant or null; a claim holds until
 * `claimed_at` plus the lease. Kept apart from `games` so a snapshot write never touches it, and compared as
 * `timestamptz` by the adapter, as `schedule_months` is.
 */
export const gameRechecks = pgTable("game_rechecks", {
	gamePk: integer("game_pk").primaryKey(),
	checkedAt: text("checked_at"),
	claimedAt: text("claimed_at"),
});

/**
 * Where every owe of an edge purge takes its version (S212 review): one sequence for the table's life, so a version is
 * never reused, even after its row was settled and the URL owed again (a per-row counter would restart at 1 and let an
 * older listing's settle drop the new owe).
 */
export const owedEdgePurgeVersions = pgSequence("owed_edge_purges_version_seq");

/**
 * One row per URL whose edge purge failed and is still owed (`OwedEdgePurgeRepository`, S212): when it was last owed and
 * the version that owe took from {@link owedEdgePurgeVersions} (so settling an older listing never drops a newer owe),
 * how many retries of it have failed and when it may next be retried (an ISO instant, or null for now). Instants
 * compared as `timestamptz` by the adapter.
 *
 * A path-only owe (`/api/v1/…`, S161's win-probability fill) keeps its retry time in `path_retry_at` instead, and its
 * `retry_at` holds `'infinity'` (S219): a Worker from before S161 lists by `retry_at` alone and sends what it lists as it
 * is, so it must never reach those rows (see `PostgresOwedEdgePurgeRepository`).
 */
export const owedEdgePurges = pgTable("owed_edge_purges", {
	url: text("url").primaryKey(),
	owedAt: text("owed_at").notNull(),
	version: bigint("version", {
		mode: "number",
	}).notNull().default(sql`nextval('owed_edge_purges_version_seq')`),
	failures: integer("failures").notNull().default(0),
	retryAt: text("retry_at"),
	pathRetryAt: text("path_retry_at"),
});

/**
 * One game snapshot per game (`GameRepository`): its day for `listByDate`, the document for queries into it.
 *
 * `late_asks_owed_at` (S260 AC 2; owner, 2026-11-28: "Column on the stored row (Recommended)") is when a digest marked the
 * game as owing its after-response asks (an ISO instant, compared as text: every writer formats it with `toISOString`, so
 * text order is time order and the partial index serves the lookup), null when it owes none. It sits outside the document,
 * so it is never hashed or served, and only its own statements set or clear it: the versioned upsert never names it.
 */
export const games = pgTable("games", {
	gamePk: integer("game_pk").primaryKey(),
	officialDate: text("official_date").notNull(),
	version: integer("version").notNull(),
	document: jsonb("document").$type<GameSnapshot>().notNull(),
	lateAsksOwedAt: text("late_asks_owed_at"),
}, (t) => [
	index("games_official_date").on(t.officialDate),
	index("games_document_gin").using("gin", t.document),
	// S260 AC 2: the marked-game lookup reads the marked rows alone, oldest mark first.
	index("games_late_asks_owed").on(t.lateAsksOwedAt).where(sql`${t.lateAsksOwedAt} IS NOT NULL`),
]);

/**
 * The extras repair walk's cursor (`ExtrasRepairRepository`, S260 AC 4): one row (`id` 1, held to it by a CHECK), made by
 * the first tick. The walk goes on before `before_date` and `before_game_pk` (null before it starts), `done` once it has
 * ended, `state` its give-up counts, and `lease_until` (an ISO instant, compared as text) until when a tick holds it.
 */
export const extrasRepair = pgTable("extras_repair", {
	id: integer("id").primaryKey(),
	beforeDate: text("before_date"),
	beforeGamePk: integer("before_game_pk"),
	done: boolean("done").notNull().default(false),
	state: jsonb("state").$type<ExtrasRepairState>().notNull().default(sql`'{"sources":{}}'::jsonb`),
	leaseUntil: text("lease_until"),
}, (t) => [check("extras_repair_one_row", sql`${t.id} = 1`)]);

/**
 * MLB's players and their ids on FanGraphs and Baseball-Reference (`PlayerIdRepository`, S209), keyed by MLB's
 * person id: a row for each Chadwick register row with an MLB id and at least one of the two ids, MLB's
 * cross-references filling an id the register lacks. `register_file` names the register file the row came from,
 * so a file's sync deletes exactly the rows that file dropped. Public facts about players; no user data. No index
 * beyond the key: the only other read is that delete, a scan of about 24,000 rows at most once a day a file.
 */
export const playerIds = pgTable("player_ids", {
	personId: integer("person_id").primaryKey(),
	fangraphsId: text("fangraphs_id"),
	bbrefId: text("bbref_id"),
	registerFile: text("register_file").notNull(),
});

/**
 * The register sync's state per file (S209): the ETag of the copy last written (null when the register sent
 * none), when it was last synced (written, or answered unchanged) and when a run last claimed it (ISO instants,
 * compared as `timestamptz`, as `schedule_months`' are). Sixteen rows at most.
 */
export const playerRegisterFiles = pgTable("player_register_files", {
	file: text("file").primaryKey(),
	etag: text("etag"),
	syncedAt: text("synced_at"),
	triedAt: text("tried_at"),
});

/**
 * BT's own per-player facts from each extracted game (`PlayerFactsRepository`, S233 AC 4): a row per game, player and
 * role (`batter` or `pitcher`, held by a CHECK), the player's team and `PlayerGameFacts`' counts and sums. MLB-derived;
 * no user data. About 80,000 rows a season, so no retention: they are the season's figures. Replaced a game at a time,
 * with the game's record, in one statement. The `season` index serves `max(season)` (S237's check); S237's ranking and
 * S230's pass read a season's rows by game key through `player_facts_games`, since a `WHERE season = …` read let the
 * planner scan both seasons. `barrels` (S237 AC 1a) was added later with a constant default, so no stored row was
 * rewritten; it is the last column.
 */
export const playerGameFactRows = pgTable("player_game_facts", {
	season: integer("season").notNull(),
	gamePk: integer("game_pk").notNull(),
	playerId: integer("player_id").notNull(),
	role: text("role").notNull(),
	teamId: integer("team_id").notNull(),
	plateAppearances: integer("plate_appearances").notNull(),
	strikeouts: integer("strikeouts").notNull(),
	walks: integer("walks").notNull(),
	battedBalls: integer("batted_balls").notNull(),
	launchSpeedSum: doublePrecision("launch_speed_sum").notNull(),
	launchSpeedMax: doublePrecision("launch_speed_max"),
	hardHitBalls: integer("hard_hit_balls").notNull(),
	pitches: integer("pitches").notNull(),
	swings: integer("swings").notNull(),
	whiffs: integer("whiffs").notNull(),
	zonePitches: integer("zone_pitches").notNull(),
	outOfZonePitches: integer("out_of_zone_pitches").notNull(),
	chases: integer("chases").notNull(),
	trackedSwings: integer("tracked_swings").notNull(),
	batSpeedSum: doublePrecision("bat_speed_sum").notNull(),
	fourSeamPitches: integer("four_seam_pitches").notNull(),
	fourSeamSpeedSum: doublePrecision("four_seam_speed_sum").notNull(),
	fourSeamSpinPitches: integer("four_seam_spin_pitches").notNull(),
	fourSeamSpinSum: doublePrecision("four_seam_spin_sum").notNull(),
	curveballSpinPitches: integer("curveball_spin_pitches").notNull(),
	curveballSpinSum: doublePrecision("curveball_spin_sum").notNull(),
	extensionPitches: integer("extension_pitches").notNull(),
	extensionSum: doublePrecision("extension_sum").notNull(),
	barrels: integer("barrels").notNull().default(0),
}, (t) => [
	primaryKey({
		columns: [t.gamePk, t.playerId, t.role],
	}),
	check("player_game_facts_role", sql`${t.role} IN ('batter', 'pitcher')`),
	index("player_game_facts_season").on(t.season),
]);

/**
 * The CHECK every player-facts instant column carries (S233): an ISO instant as `toISOString` writes it, so text order
 * is time order and the lease, rest and watermark comparisons (all text) stay right; a writer formatting another way
 * (`now()::text`) is refused, never silently mis-ordered. Bracket classes, so no backslash passes through JS or SQL.
 */
const ISO_INSTANT_PATTERN = sql.raw("'^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[.][0-9]{3}Z$'");

/**
 * The player-facts step's record per game (S233 AC 4–5): its season, date, type and teams, the final code it was
 * recorded at, the game version and extractor version of its facts, and when it was extracted, claimed and last tried
 * (ISO instants written with `toISOString`, held by a CHECK each, so text order is time order and the indexes serve
 * the range reads). `extracted_at` is when its facts last changed (a write that added, removed or changed a stored row, or filed them
 * under another season or date; an equal re-extraction leaves it, S230 review), so the
 * `(season, extracted_at)` index serves the batch gate's newest-extraction read, and the partial `claimed_at` index its
 * live-claim read, which only ever finds the few claimed rows (S233 AC 7).
 */
export const playerFactsGames = pgTable("player_facts_games", {
	gamePk: integer("game_pk").primaryKey(),
	season: integer("season").notNull(),
	officialDate: text("official_date").notNull(),
	gameType: text("game_type"),
	homeTeamId: integer("home_team_id"),
	awayTeamId: integer("away_team_id"),
	statusCode: text("status_code"),
	extractedVersion: integer("extracted_version"),
	extractorVersion: integer("extractor_version"),
	extractedAt: text("extracted_at"),
	claimedAt: text("claimed_at"),
	triedAt: text("tried_at"),
}, (t) => [
	index("player_facts_games_season_extracted").on(t.season, t.extractedAt),
	index("player_facts_games_claimed").on(t.claimedAt).where(sql`${t.claimedAt} IS NOT NULL`),
	check("player_facts_games_extracted_at_instant", sql`${t.extractedAt} ~ ${ISO_INSTANT_PATTERN}`),
	check("player_facts_games_claimed_at_instant", sql`${t.claimedAt} ~ ${ISO_INSTANT_PATTERN}`),
	check("player_facts_games_tried_at_instant", sql`${t.triedAt} ~ ${ISO_INSTANT_PATTERN}`),
]);

/**
 * The player-facts sweep's cursor (S233 AC 5): one row (`id` 1, held by a CHECK), made by the first run. `sweep_date` is
 * the date the pass has reached (null: start at the lookback edge), `pass_extractor_version` the extractor version the
 * pass runs at, `passes_finished` the passes completed at it, and `rest_until` until when a finished pass rests (both
 * instants held by the same CHECK as the records').
 */
export const playerFactsSweep = pgTable("player_facts_sweep", {
	id: integer("id").primaryKey(),
	sweepDate: text("sweep_date"),
	passExtractorVersion: integer("pass_extractor_version").notNull(),
	passesFinished: integer("passes_finished").notNull().default(0),
	passStartedAt: text("pass_started_at").notNull(),
	restUntil: text("rest_until"),
}, (t) => [
	check("player_facts_sweep_one_row", sql`${t.id} = 1`),
	check("player_facts_sweep_pass_started_at_instant", sql`${t.passStartedAt} ~ ${ISO_INSTANT_PATTERN}`),
	check("player_facts_sweep_rest_until_instant", sql`${t.restUntil} ~ ${ISO_INSTANT_PATTERN}`),
]);

/**
 * `PitchTypeCounts`' columns (S230), in `PITCH_TYPE_COUNT_FIELDS`' order, for both tables that hold them (a game's and a
 * season's): fresh column builders each call, since a builder belongs to one table.
 */
function pitchTypeCountColumns()
{
	return {
		pitches: integer("pitches").notNull(),
		swings: integer("swings").notNull(),
		whiffs: integer("whiffs").notNull(),
		battedBalls: integer("batted_balls").notNull(),
		hardHitBalls: integer("hard_hit_balls").notNull(),
		twoStrikePitches: integer("two_strike_pitches").notNull(),
		putAways: integer("put_aways").notNull(),
		plateAppearances: integer("plate_appearances").notNull(),
		atBats: integer("at_bats").notNull(),
		hits: integer("hits").notNull(),
		totalBases: integer("total_bases").notNull(),
		strikeouts: integer("strikeouts").notNull(),
		walks: integer("walks").notNull(),
	};
}

/** The CHECK that a role is a batter's or a pitcher's, as `player_game_facts` holds it. */
const ROLE_CHECK = (role: unknown) => sql`${role} IN ('batter', 'pitcher')`;

/**
 * BT's results by pitch type from each extracted game (S230 AC 2: `playerGamePitchTypeFacts`): a row per game, player,
 * role and pitch type (MLB's code, or `none`), `PitchTypeCounts`' counts in `PITCH_TYPE_COUNT_FIELDS`' order. Written
 * in the same statement as the game's `player_game_facts` and record. About 160 rows a game, 390,000 a season. The
 * `season` index serves `max(season)` (the check's and the route's `servedSeason`) and the retention delete; the daily
 * pass reads a season's rows by game key through `player_facts_games`, never by this index (a `WHERE season = …` read
 * let the planner scan both seasons).
 */
export const playerGamePitchTypeFactRows = pgTable("player_game_pitch_type_facts", {
	season: integer("season").notNull(),
	gamePk: integer("game_pk").notNull(),
	playerId: integer("player_id").notNull(),
	role: text("role").notNull(),
	pitchType: text("pitch_type").notNull(),
	...pitchTypeCountColumns(),
}, (t) => [
	primaryKey({
		columns: [t.gamePk, t.playerId, t.role, t.pitchType],
	}),
	check("player_game_pitch_type_facts_role", ROLE_CHECK(t.role)),
	index("player_game_pitch_type_facts_season").on(t.season),
]);

/**
 * The current season's results by pitch type stored with each game (S230 AC 3; owner, 2026-11-28: "Can we store the
 * running totals with the game, not the player? Each game could just have a running totals blob for the players in the
 * game, which just requires one row per game"): for each player of the game, per role and pitch type, the counts of his
 * games of the season dated before the game's `official_date` (the date it was computed for), `totals` a JSON object of
 * player id → `[role, pitchType, …counts]` arrays. `watermark` is the facts watermark it was last computed at (an upsert
 * overwrites a row only from one at least as new, ADR-022, and always moves it), `computed_at` when its numbers last
 * changed (a rewrite that leaves its date and totals equal keeps it, so the route's lifetime counts from it). The `(season, official_date)` index
 * serves the check's and the writes' reads of one date's rows and the delete of other seasons'.
 */
export const gamePitchTypeTotals = pgTable("game_pitch_type_totals", {
	gamePk: integer("game_pk").primaryKey(),
	season: integer("season").notNull(),
	officialDate: text("official_date").notNull(),
	watermark: text("watermark").notNull(),
	computedAt: text("computed_at").notNull(),
	totals: jsonb("totals").$type<Record<string, (string | number)[][]>>().notNull(),
}, (t) => [
	index("game_pitch_type_totals_season_date").on(t.season, t.officialDate),
	check("game_pitch_type_totals_watermark_instant", sql`${t.watermark} ~ ${ISO_INSTANT_PATTERN}`),
	check("game_pitch_type_totals_computed_at_instant", sql`${t.computedAt} ~ ${ISO_INSTANT_PATTERN}`),
]);

/**
 * An earlier season's full results by pitch type (S230 AC 4; owner, 2026-11-28: "Actually scratch that, use the season
 * total for earlier seasons with a callout at the top saying certain stats may be iffy"): per season, player, role and
 * pitch type, the sum of the season's `player_game_pitch_type_facts`. Counts only. About 8,000 rows, written about once
 * after the season ends.
 */
export const playerPitchTypeResults = pgTable("player_pitch_type_results", {
	season: integer("season").notNull(),
	playerId: integer("player_id").notNull(),
	role: text("role").notNull(),
	pitchType: text("pitch_type").notNull(),
	...pitchTypeCountColumns(),
}, (t) => [
	primaryKey({
		columns: [t.season, t.playerId, t.role, t.pitchType],
	}),
	check("player_pitch_type_results_role", ROLE_CHECK(t.role)),
]);

/**
 * The results-by-pitch-type step's state (S230 AC 4): a row per season and kind (`current`, the per-game totals;
 * `earlier`, an earlier season's full totals): the facts watermark its last run read (the season's newest
 * `extracted_at` then; it moves with each run), when the pass last reached its span's end (`ran_at`, or the season's
 * first run), the resume date of a pass not yet through (`resume_date`, `current` only), when any write last set it
 * (`written_at`), and for `current` the today step's watermark and date. Every write's first CTE compares and sets it,
 * matching `written_at` and `resume_date`, so of two writes built from one read only the first changes anything.
 */
export const playerPitchTypeAggregations = pgTable("player_pitch_type_aggregations", {
	season: integer("season").notNull(),
	kind: text("kind").notNull(),
	watermark: text("watermark").notNull(),
	ranAt: text("ran_at").notNull(),
	todayWatermark: text("today_watermark"),
	todayDate: text("today_date"),
	resumeDate: text("resume_date"),
	writtenAt: text("written_at").notNull(),
}, (t) => [
	primaryKey({
		columns: [t.season, t.kind],
	}),
	check("player_pitch_type_aggregations_kind", sql`${t.kind} IN ('current', 'earlier')`),
	check("player_pitch_type_aggregations_watermark_instant", sql`${t.watermark} ~ ${ISO_INSTANT_PATTERN}`),
	check("player_pitch_type_aggregations_ran_at_instant", sql`${t.ranAt} ~ ${ISO_INSTANT_PATTERN}`),
	check("player_pitch_type_aggregations_today_watermark_instant", sql`${t.todayWatermark} ~ ${ISO_INSTANT_PATTERN}`),
	check("player_pitch_type_aggregations_written_at_instant", sql`${t.writtenAt} ~ ${ISO_INSTANT_PATTERN}`),
]);

/**
 * BT's own percentile rankings (S237 AC 2; owner, 2026-11-28: "Compute our own (Recommended)"): per season, player
 * (`person_id`) and metric (a `PERCENTILE_METRICS` id), BT's value of the metric and its percentile, 1 to 100 (a CHECK).
 * Replaced a season at a time by the ranking statement (`playerPercentileRankStatement`), an upsert of the new keys and
 * a delete of the absent ones; read by the percentiles route by its primary key, whose leading `season` also serves the
 * route's `max(season)`. About 19 metrics × a few hundred players a season. MLB-derived; no user data.
 */
export const playerPercentiles = pgTable("player_percentiles", {
	season: integer("season").notNull(),
	personId: integer("person_id").notNull(),
	metric: text("metric").notNull(),
	value: doublePrecision("value").notNull(),
	percentile: integer("percentile").notNull(),
}, (t) => [
	primaryKey({
		columns: [t.season, t.personId, t.metric],
	}),
	check("player_percentiles_percentile", sql`${t.percentile} BETWEEN 1 AND 100`),
]);

/**
 * The ranking's state per season (S237 AC 2–3): the facts watermark it last ranked (the season's newest `extracted_at`
 * then) and when. The ranking statement's first CTE compares and sets it on the values the gate read (a season's first
 * ranking inserts it, `ON CONFLICT DO NOTHING`), so of two rankings from one gate reading only the first writes.
 */
export const playerPercentileRankings = pgTable("player_percentile_rankings", {
	season: integer("season").primaryKey(),
	watermark: text("watermark").notNull(),
	rankedAt: text("ranked_at").notNull(),
}, (t) => [
	check("player_percentile_rankings_watermark_instant", sql`${t.watermark} ~ ${ISO_INSTANT_PATTERN}`),
	check("player_percentile_rankings_ranked_at_instant", sql`${t.rankedAt} ~ ${ISO_INSTANT_PATTERN}`),
]);

/** The five projected documents per game (`GameProjectionRepository`), versioned by `header.version`. */
export const gameProjections = pgTable("game_projections", {
	gamePk: integer("game_pk").primaryKey(),
	version: integer("version").notNull(),
	document: jsonb("document").$type<GameProjection>().notNull(),
});

/** One post-game replay artifact per game (`ReplayArtifactRepository`, S22). */
export const replayArtifacts = pgTable("replay_artifacts", {
	gamePk: integer("game_pk").primaryKey(),
	version: integer("version").notNull(),
	document: jsonb("document").$type<ReplayArtifact>().notNull(),
});

/**
 * Each ballpark's field drawing (`VenueFieldRepository`, S105), by MLB venue id: Savant's SVG after `sanitizeFieldSvg`,
 * or null when BT asked and got none; `fetched_at` (ISO, when BT asked) is its version, newer only (ADR-022).
 */
export const venueFields = pgTable("venue_fields", {
	venueId: integer("venue_id").primaryKey(),
	svg: text("svg"),
	fetchedAt: text("fetched_at").notNull(),
});

/**
 * The anonymous daily clip counts (`ClipEngagementRepository`, S174): keyed by the clip's media id, its game, the UTC day
 * (`YYYY-MM-DD`, text like every BT date), the event and the clip's place in the game's ranked Videos list (0 when opened
 * directly), and holding only the count beside them. No column says who watched: no user, session, address, device,
 * browser or time finer than the day (S174 AC 5). The key leads with the game, which `countsFor` reads by; the day index
 * serves `exportRange`. The checks hold the route's own bounds, so no writer can store what the route refuses.
 */
export const clipEngagement = pgTable("clip_engagement", {
	mediaId: text("media_id").notNull(),
	gamePk: integer("game_pk").notNull(),
	viewDay: text("view_day").notNull(),
	event: text("event").$type<ClipViewEvent>().notNull(),
	shownPosition: integer("shown_position").notNull(),
	count: integer("count").notNull(),
}, (t) => [
	primaryKey({
		columns: [t.gamePk, t.mediaId, t.viewDay, t.event, t.shownPosition],
	}),
	index("clip_engagement_view_day").on(t.viewDay),
	// A day, never a finer time.
	check("clip_engagement_view_day_format", sql`${t.viewDay} ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'`),
	check("clip_engagement_event", sql`${t.event} IN ('start', 'complete')`),
	check("clip_engagement_shown_position", sql`${t.shownPosition} BETWEEN 0 AND 100`),
	check("clip_engagement_count", sql`${t.count} > 0`),
]);

/** BT's own users (ADR-019): the profile, keyed by BT's uid. Personal: `BT database: users`. */
export const users = pgTable("users", {
	uid: text("uid").primaryKey(),
	email: text("email").notNull(),
	displayName: text("display_name"),
	patreonUserId: text("patreon_user_id"),
	role: text("role").notNull(),
	createdAt: text("created_at").notNull(),
	updatedAt: text("updated_at").notNull(),
});

/** What each user may use, beside the profile; goes with the user. Personal: `BT database: users`. */
export const entitlements = pgTable("entitlements", {
	uid: text("uid").primaryKey().references(() => users.uid, {
		onDelete: "cascade",
	}),
	tier: text("tier").notNull(),
	fasterLiveRefresh: boolean("faster_live_refresh").notNull(),
	cloudSyncedSettings: boolean("cloud_synced_settings").notNull(),
	savantLinks: boolean("savant_links").notNull(),
});

/**
 * Staging's backer tier override (S215): the tier a tester chose to see BT as, one row per user,
 * kept apart from `entitlements` (the real tier, which only a Patreon link writes) so setting it
 * never touches the real tier or Patreon. For staging tests only: production's deploy-time config
 * refuses the override on the server and never reads this table. Goes with the user. Personal:
 * `BT database: users` (the tester's chosen entitlement tier).
 */
export const tierOverrides = pgTable("tier_overrides", {
	uid: text("uid").primaryKey().references(() => users.uid, {
		onDelete: "cascade",
	}),
	tier: text("tier").$type<PatronTier>().notNull(),
});

/** A provider account (provider, subject) linked to one BT uid (ADR-019). Personal: `BT database: users`. */
export const identityLinks = pgTable("identity_links", {
	provider: text("provider").notNull(),
	subject: text("subject").notNull(),
	uid: text("uid").notNull(),
}, (t) => [
	primaryKey({
		columns: [t.provider, t.subject],
	}),
	index("identity_links_uid").on(t.uid),
]);

/** Each account's settings document (ADR-027, S6), typed column by column. Personal: `BT database: settings`. */
export const accountSettings = pgTable("account_settings", {
	uid: text("uid").primaryKey(),
	favoriteTeamIds: integer("favorite_team_ids").array().notNull(),
	opensFirst: text("opens_first").$type<AccountSettings["opensFirst"]>().notNull(),
	gameRowSlot: text("game_row_slot").$type<AccountSettings["gameRowSlot"]>().notNull(),
	collapseNonFavorites: boolean("collapse_non_favorites").notNull(),
	hideScores: boolean("hide_scores").notNull(),
	videoPlayer: text("video_player").$type<AccountSettings["videoPlayer"]>().notNull(),
	// S209: a row written before the column existed reads MLB.com, the house default.
	statsProvider: text("stats_provider").$type<AccountSettings["statsProvider"]>().notNull().default("mlb"),
	version: integer("version").notNull(),
});

/** Deleted uids and when (ADR-028): the one record kept after a deletion, re-applied after a restore. */
export const deletionLog = pgTable("deletion_log", {
	id: serial("id").primaryKey(),
	uid: text("uid").notNull(),
	deletedAt: text("deleted_at").notNull(),
});

/**
 * The Patreon members snapshot (`PatreonSnapshotRepository`, S298 AC 4): one row per member of BT's campaign who ever
 * paid, read once with the creator's token before the owner retires the tiers (owner, 2026-12-03: *"Yes, snapshot
 * first (Recommended)"*), keyed by the Patreon user id S259 looks a linking fan up by. It keeps only what AC 3 names:
 * the tiers the member was entitled to at the read (`[{ id, title, amountCents }]`), `patron_status`,
 * `campaign_lifetime_support_cents`, `pledge_relationship_start` and when it was first read (an ISO time, compared as
 * text: every writer formats it with `toISOString`). The read-time index serves the age-out's one delete a tick.
 * Personal: `BT database: Patreon members snapshot`, most of it about people who are not BT users (ADR-028).
 */
export const patreonMembers = pgTable("patreon_members", {
	patreonUserId: text("patreon_user_id").primaryKey(),
	tiers: jsonb("tiers").$type<PatreonSnapshotTier[]>().notNull(),
	patronStatus: text("patron_status"),
	campaignLifetimeSupportCents: integer("campaign_lifetime_support_cents").notNull(),
	pledgeRelationshipStart: text("pledge_relationship_start"),
	readAt: text("read_at").notNull(),
}, (t) => [index("patreon_members_read_at").on(t.readAt)]);

/**
 * The snapshot read's progress (S298 AC 5): one row (`id` 1, held to it by a CHECK), made by its first write (a page's
 * cursor, a 429's wait, a refusal or the completion). The cursor to ask next, the completion record (`completed_at` and
 * `member_count`, how many members were kept then), the time before which a 429 asked BT not to ask (`not_before`), and
 * the 401, 403 or 404 that stopped the read (`refused_status`) with a digest of the credentials it refused (`refused_fingerprint`:
 * 16 hex characters of SHA-256 over the campaign id and token, neither recoverable from it), so a corrected token or
 * campaign id reads again. It outlives every member's row and holds no personal data: counts, times, a cursor and that
 * digest.
 */
export const patreonSnapshot = pgTable("patreon_snapshot", {
	id: integer("id").primaryKey(),
	cursor: text("cursor"),
	completedAt: text("completed_at"),
	memberCount: integer("member_count"),
	notBefore: text("not_before"),
	refusedStatus: integer("refused_status"),
	refusedFingerprint: text("refused_fingerprint"),
}, (t) => [check("patreon_snapshot_one_row", sql`${t.id} = 1`)]);

/**
 * The AI spend meter's running total per UTC month (S176 AC 5): `used` is spent plus reserved, raised by one conditional
 * `UPDATE … WHERE used + amount <= cap`, so the row lock makes two reservations racing for the last dollars take turns
 * and one is refused. Settling a call moves it by the difference; releasing one takes its amount back.
 */
export const aiSpendMonths = pgTable("ai_spend_months", {
	month: text("month").primaryKey(),
	used: doublePrecision("used").notNull(),
}, (t) => [
	check("ai_spend_months_month_format", sql`${t.month} ~ '^[0-9]{4}-[0-9]{2}$'`),
]);

/**
 * Each reservation the meter made (S176 AC 5): its most cost (`amount`), and once settled what the call cost
 * (`actual`). An immediate reservation unsettled for 15 minutes counts as spent; a batch one (S178) stays reserved.
 */
export const aiSpend = pgTable("ai_spend", {
	id: text("id").primaryKey(),
	month: text("month").notNull(),
	amount: doublePrecision("amount").notNull(),
	actual: doublePrecision("actual"),
	mode: text("mode").$type<AiCallMode>().notNull(),
	reservedAt: text("reserved_at").notNull(),
	settledAt: text("settled_at"),
}, (t) => [
	index("ai_spend_month").on(t.month),
	check("ai_spend_mode", sql`${t.mode} IN ('immediate', 'batch')`),
]);

/** The owner's budget emails sent (S176 AC 5): one `alert` (80%) and one `stopped` a month at most. */
export const aiAlerts = pgTable("ai_alerts", {
	month: text("month").notNull(),
	kind: text("kind").notNull(),
	sentAt: text("sent_at").notNull(),
}, (t) => [
	primaryKey({
		columns: [t.month, t.kind],
	}),
	check("ai_alerts_kind", sql`${t.kind} IN ('alert', 'stopped')`),
]);

/** Once-a-day markers (S176 AC 5, AC 6): a warning that `AI_ALERT_EMAIL` is unset is logged once a UTC day. */
export const aiMarkers = pgTable("ai_markers", {
	name: text("name").notNull(),
	day: text("day").notNull(),
}, (t) => [
	primaryKey({
		columns: [t.name, t.day],
	}),
]);

/**
 * Every AI item (S176 AC 7, AC 8), one per key (`key`, unique): the key's parts, the fact pack and its hash, the verdict
 * and when it was reached (a failure's UTC day comes from it), the transport attempts, what was published, the total
 * cost and the owner's correction. Game data and the owner's words only: no user id.
 */
export const aiItems = pgTable("ai_items", {
	id: text("id").primaryKey(),
	key: text("key").notNull(),
	job: text("job").notNull(),
	subject: text("subject").notNull(),
	sourceVersion: text("source_version").notNull(),
	promptVersion: text("prompt_version").notNull(),
	writerModel: text("writer_model").notNull(),
	checkerModel: text("checker_model").notNull(),
	facts: jsonb("facts").$type<AiFactPack>().notNull(),
	factsHash: text("facts_hash").notNull(),
	verdict: text("verdict").$type<AiVerdict>().notNull(),
	verdictAt: text("verdict_at").notNull(),
	attempts: integer("attempts").notNull(),
	published: text("published"),
	costUsd: doublePrecision("cost_usd").notNull(),
	correctionText: text("correction_text"),
	correctionNote: text("correction_note"),
	correctedAt: text("corrected_at"),
}, (t) => [
	uniqueIndex("ai_items_key").on(t.key),
	index("ai_items_verdict_at").on(t.verdictAt),
	check("ai_items_verdict", sql`${t.verdict} IN ('verified', 'failed', 'budget_stopped', 'retryable')`),
]);

/** Each round of an item's verification loop (S176 AC 8): the draft, both checks' errors, tokens and cost. */
export const aiRounds = pgTable("ai_rounds", {
	itemId: text("item_id").notNull().references(() => aiItems.id, {
		onDelete: "cascade",
	}),
	seq: integer("seq").notNull(),
	kind: text("kind").$type<AiRoundKind>().notNull(),
	model: text("model").notNull(),
	draft: text("draft"),
	ruleErrors: jsonb("rule_errors").$type<string[]>().notNull(),
	agentErrors: jsonb("agent_errors").$type<string[]>().notNull(),
	usage: jsonb("usage").$type<AiUsage>().notNull(),
	costUsd: doublePrecision("cost_usd").notNull(),
	at: text("at").notNull(),
	failure: text("failure"),
}, (t) => [
	primaryKey({
		columns: [t.itemId, t.seq],
	}),
]);

/** The UTC days whose failure report email went out (S176 AC 6), set only after the send succeeds. */
export const aiFailureDays = pgTable("ai_failure_days", {
	day: text("day").primaryKey(),
	sentAt: text("sent_at").notNull(),
});
