import type { UserProfile } from "@bt/domain";
import {
	DOWNLOADS_STORE, MAIL_STORE, PATREON_SNAPSHOT_STORE, SETTINGS_STORE, USERS_STORE,
} from "./personal-data.js";

/**
 * Whether something BT keeps is personal data (ADR-028). A `personal` label
 * names the registered `PersonalDataStore` that deletes it, so labeling data
 * personal without a way to delete it fails `findUnlabeled`.
 */
export type DataLabel = PersonalLabel | NotPersonalLabel | RetainedLabel;

type PersonalLabel = {
	kind: "personal";
	/** The registered store (`personal-data.ts`) whose `deleteFor` removes it. */
	deletedBy: string;
};

type NotPersonalLabel = {
	kind: "none";
	/** Why it holds nothing personal, so a reviewer can check the claim. */
	why: string;
};

/**
 * Kept after a deletion on purpose (ADR-028): only the deletion log, which must
 * outlive the user so a restored backup can be cleaned again. Allowed on the
 * entries in {@link RETAINED_ALLOWED} and nowhere else.
 */
type RetainedLabel = {
	kind: "retained";
	why: string;
};

/** The one thing ADR-028 keeps after a deletion: the log of deleted uids, in each store that holds it (S50: Postgres). */
export const RETAINED_ALLOWED: readonly string[] = ["InMemoryDeletionLog", "PostgresDeletionLog", "deletion_log"];

/**
 * The data classification manifest (ADR-028). Every repository class, every
 * `UserProfile` field and every adapter directory is labeled here; the test
 * beside this file discovers each of them from source and fails on any that is
 * missing. S50 adds the Postgres tables and columns in the same change that
 * creates them.
 */
export const DATA_CLASSIFICATION = {
	/** Classes in `functions/src/adapters/memory/repos.ts`. */
	repositoryClasses: {
		InMemoryScheduleRepository: {
			kind: "none",
			why: "MLB schedules; no user data",
		},
		InMemoryGameRepository: {
			kind: "none",
			why: "MLB game snapshots, and the mark of a game owing its after-response asks (S260); no user data",
		},
		InMemoryExtrasRepairRepository: {
			kind: "none",
			why: "the extras repair walk's cursor over stored MLB games and its give-up counts (S260); no user data",
		},
		InMemoryOwedEdgePurgeRepository: {
			kind: "none",
			why: "BT URLs whose Cloudflare edge purge failed and is still owed (S212); no user data",
		},
		InMemoryGameProjectionRepository: {
			kind: "none",
			why: "projections of MLB games; no user data",
		},
		InMemoryGameStateRepository: {
			kind: "none",
			why: "each MLB game's status, linescore and on-field moment (S150); no user data",
		},
		InMemoryReplayArtifactRepository: {
			kind: "none",
			why: "MLB live-feed replay patches; no user data",
		},
		InMemoryPlayerFactsRepository: {
			kind: "none",
			why: "BT's own per-player facts from stored MLB games (counts and sums per player, role and game), each game's extraction record and the sweep's cursor (S233); public facts about players, no user data",
		},
		InMemoryPitchTypeResultsRepository: {
			kind: "none",
			why: "BT's own results by pitch type from stored MLB games (counts per player, role, pitch type and game, the current season's totals before each game, an earlier season's totals) and the step's state rows (S230); public facts about players, no user data",
		},
		InMemoryPlayerPercentileRepository: {
			kind: "none",
			why: "BT's own percentile rankings of players (per season, player and metric, BT's value and its percentile) and the ranking's state per season (S237); public facts about players, no user data",
		},
		InMemoryPlayerIdRepository: {
			kind: "none",
			why: "MLB person ids and their FanGraphs and Baseball-Reference ids (S209), public facts about players; no user data",
		},
		InMemoryVenueFieldRepository: {
			kind: "none",
			why: "each ballpark's field drawing from Baseball Savant, by MLB venue id (S105); no user data",
		},
		InMemoryClipEngagementRepository: {
			kind: "none",
			why: "anonymous daily counts per clip; nothing about who watched (S174): how many times each clip of a game was started and finished, by UTC day and its place in the game's ranked Videos list; no user, session, address, device or browser",
		},
		InMemoryAiSpendRepository: {
			kind: "none",
			why: "the AI spend meter's test double (S176 AC 5): dollar amounts, budget email flags and warning markers; no user data",
		},
		InMemoryAiOutputRepository: {
			kind: "none",
			why: "the AI log's test double (S176 AC 8): game data and the owner's own corrections, no fan's data; no user id stored",
		},
		InMemoryUserRepository: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		InMemorySettingsRepository: {
			kind: "personal",
			deletedBy: SETTINGS_STORE,
		},
		InMemoryDeletionLog: {
			kind: "retained",
			why: "deleted uids and times only, re-applied after a backup restore (ADR-028)",
		},
		InMemoryExportStore: {
			kind: "personal",
			deletedBy: DOWNLOADS_STORE,
		},
		InMemoryMailer: {
			kind: "personal",
			deletedBy: MAIL_STORE,
		},
		// S298: the Patreon members snapshot (Patreon user ids, tiers, status, lifetime support, pledge start), most of it
		// about people who are not BT users: deleted by S259's claim, the age-out, and for a BT user through their account.
		InMemoryPatreonSnapshotRepository: {
			kind: "personal",
			deletedBy: PATREON_SNAPSHOT_STORE,
		},
		// The Postgres adapter (S50) backs the same ports under the same registered stores.
		PostgresScheduleRepository: {
			kind: "none",
			why: "MLB schedules; no user data",
		},
		PostgresGameRepository: {
			kind: "none",
			why: "MLB game snapshots, and per game (late_asks_owed_at) when a digest marked it as owing its after-response asks, S260; no user data",
		},
		PostgresExtrasRepairRepository: {
			kind: "none",
			why: "the extras repair walk's cursor over stored MLB games and its give-up counts (S260); no user data",
		},
		PostgresOwedEdgePurgeRepository: {
			kind: "none",
			why: "BT URLs whose Cloudflare edge purge failed and is still owed (S212); no user data",
		},
		PostgresGameProjectionRepository: {
			kind: "none",
			why: "projections of MLB games; no user data",
		},
		PostgresGameStateRepository: {
			kind: "none",
			why: "each MLB game's status, linescore and on-field moment (S150); no user data",
		},
		PostgresReplayArtifactRepository: {
			kind: "none",
			why: "MLB live-feed replay patches; no user data",
		},
		PostgresPlayerFactsRepository: {
			kind: "none",
			why: "BT's own per-player facts from stored MLB games (counts and sums per player, role and game), each game's extraction record and the sweep's cursor (S233); public facts about players, no user data",
		},
		PostgresPitchTypeResultsRepository: {
			kind: "none",
			why: "BT's own results by pitch type from stored MLB games (counts per player, role, pitch type and game, the current season's totals before each game, an earlier season's totals) and the step's state rows (S230); public facts about players, no user data",
		},
		PostgresPlayerPercentileRepository: {
			kind: "none",
			why: "BT's own percentile rankings of players (per season, player and metric, BT's value and its percentile) and the ranking's state per season (S237); public facts about players, no user data",
		},
		PostgresPlayerIdRepository: {
			kind: "none",
			why: "MLB person ids and their FanGraphs and Baseball-Reference ids (S209), public facts about players; no user data",
		},
		PostgresVenueFieldRepository: {
			kind: "none",
			why: "each ballpark's field drawing from Baseball Savant, by MLB venue id (S105); no user data",
		},
		PostgresClipEngagementRepository: {
			kind: "none",
			why: "anonymous daily counts per clip; nothing about who watched (S174): how many times each clip of a game was started and finished, by UTC day and its place in the game's ranked Videos list; no user, session, address, device or browser",
		},
		PostgresAiSpendRepository: {
			kind: "none",
			why: "the AI spend meter (S176 AC 5): dollar amounts per call by UTC month, the owner's budget email flags and once-a-day warning markers; no user data",
		},
		PostgresAiOutputRepository: {
			kind: "none",
			why: "the AI log (S176 AC 8): fact packs, drafts, check errors, verdicts, costs and the owner's corrections; game data and the owner's own corrections, no fan's data; no user id stored (S176 AC 8)",
		},
		PostgresUserRepository: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		PostgresSettingsRepository: {
			kind: "personal",
			deletedBy: SETTINGS_STORE,
		},
		PostgresDeletionLog: {
			kind: "retained",
			why: "deleted uids and times only, re-applied after a backup restore (ADR-028)",
		},
		PostgresPatreonSnapshotRepository: {
			kind: "personal",
			deletedBy: PATREON_SNAPSHOT_STORE,
		},
	},
	/**
	 * Every table the Postgres migrations create (S50), read from the committed SQL by the
	 * manifest test, so a new table can't land unlabeled.
	 */
	postgresTables: {
		schedule_days: {
			kind: "none",
			why: "MLB schedules; no user data",
		},
		game_states: {
			kind: "none",
			why: "each MLB game's status, linescore and on-field moment (S150); no user data",
		},
		schedule_months: {
			kind: "none",
			why: "per schedule month (month), when BT last checked it against MLB (checked_at) and when a refresh last claimed it, or the time a failed fill holds it until (claimed_at; a claim holds until then plus the lease); no user data",
		},
		game_rechecks: {
			kind: "none",
			why: "per MLB game (game_pk), when the cron last re-checked it against MLB (checked_at) and when a re-check last claimed it (claimed_at; a claim holds until then plus the lease), S212; no user data",
		},
		owed_edge_purges: {
			kind: "none",
			why: "per BT URL (url) whose Cloudflare edge purge failed, when it was owed (owed_at), its owe count (version), failed retries (failures) and next retry (retry_at, or path_retry_at for a path-only URL, whose retry_at is 'infinity' so older Workers skip it, S219), S212; no user data",
		},
		games: {
			kind: "none",
			why: "MLB game snapshots, and per game (late_asks_owed_at) when a digest marked it as owing its after-response asks, S260; no user data",
		},
		extras_repair: {
			kind: "none",
			why: "one row: the extras repair walk's position over stored MLB games (before_date, before_game_pk), whether it ended (done), its give-up counts (state) and until when a tick holds it (lease_until), S260; no user data",
		},
		game_projections: {
			kind: "none",
			why: "projections of MLB games; no user data",
		},
		replay_artifacts: {
			kind: "none",
			why: "MLB live-feed replay patches; no user data",
		},
		player_game_facts: {
			kind: "none",
			why: "per MLB game, player (player_id) and role, the player's team and BT's counts and sums from the game's pitches (plate appearances, strikeouts, launch speeds, pitch speeds and spins, …), S233; public facts about players, no user data",
		},
		player_facts_games: {
			kind: "none",
			why: "per MLB game, its season, date, game type, teams and final code, and when BT extracted, claimed and last tried its player facts at which versions (S233); no user data",
		},
		player_facts_sweep: {
			kind: "none",
			why: "one row: the player-facts sweep's date, the extractor version of its pass, the passes finished, when the pass started and until when it rests (S233); no user data",
		},
		player_game_pitch_type_facts: {
			kind: "none",
			why: "per MLB game, player (player_id), role and pitch type, BT's counts from the game's pitches (pitches, swings, whiffs, put-aways, plate appearances, hits, strikeouts, …), S230; public facts about players, no user data",
		},
		game_pitch_type_totals: {
			kind: "none",
			why: "per MLB game, its season, date and a JSON blob of its players' results by pitch type before that date (counts per player id, role and pitch type), with the facts watermark it was last computed at and when its numbers last changed (S230); public facts about players, no user data",
		},
		player_pitch_type_results: {
			kind: "none",
			why: "per season, player (player_id), role and pitch type, BT's counts summed over the season (S230); public facts about players, no user data",
		},
		player_pitch_type_aggregations: {
			kind: "none",
			why: "per season and kind (current, earlier), the facts watermark and time the results-by-pitch-type step last ran at, the today step's watermark and date, the resume date of a pass not yet through and when any write last set the row (S230); no user data",
		},
		player_percentiles: {
			kind: "none",
			why: "per season, MLB player (person_id) and metric, BT's value of the metric from its own player facts and the player's percentile among the metric's pool (S237); public facts about players, no user data",
		},
		player_percentile_rankings: {
			kind: "none",
			why: "per season, the facts watermark the percentile ranking last ranked and when (S237); no user data",
		},
		player_ids: {
			kind: "none",
			why: "per MLB player (person_id), their FanGraphs and Baseball-Reference ids (fangraphs_id, bbref_id) and the Chadwick register file the row came from (register_file), S209; public facts about players, no user data",
		},
		player_register_files: {
			kind: "none",
			why: "per Chadwick register file, the ETag of the copy last synced and when it was synced and tried (S209); no user data",
		},
		clip_engagement: {
			kind: "none",
			why: "anonymous daily counts per clip; nothing about who watched (S174): the clip (media_id), its game (game_pk), the UTC day (view_day), the event (start or complete), its place in the game's ranked Videos list (shown_position) and the count; no column for a user, session, address, device, browser or time finer than the day",
		},
		venue_fields: {
			kind: "none",
			why: "each ballpark's field drawing from Baseball Savant (svg), by MLB venue id (venue_id), and when BT asked for it (fetched_at), S105; no user data",
		},
		users: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		entitlements: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		identity_links: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		// Staging's backer tier override (S215): the tester's chosen entitlement tier, under ADR-028's
		// BT database: users row like `entitlements`; the user repository's export and deletion reach it.
		tier_overrides: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		account_settings: {
			kind: "personal",
			deletedBy: SETTINGS_STORE,
		},
		deletion_log: {
			kind: "retained",
			why: "deleted uids and times only, re-applied after a backup restore (ADR-028)",
		},
		// S298: one row per Patreon campaign member who ever paid (patreon_user_id, tiers, patron_status,
		// campaign_lifetime_support_cents, pledge_relationship_start, read_at); ADR-028's `BT database: Patreon members snapshot`.
		patreon_members: {
			kind: "personal",
			deletedBy: PATREON_SNAPSHOT_STORE,
		},
		ai_spend_months: {
			kind: "none",
			why: "the AI spend meter's running total per UTC month (month, used dollars), S176 AC 5; no user data",
		},
		ai_spend: {
			kind: "none",
			why: "each AI call's reservation (id, month, most cost, actual cost, mode, times), S176 AC 5; no user data",
		},
		ai_alerts: {
			kind: "none",
			why: "which of the owner's two monthly AI budget emails went out (month, kind, time), S176 AC 5; no address and no user data",
		},
		ai_markers: {
			kind: "none",
			why: "once-a-day markers for the warning that the owner's alert address is unset (name, day), S176; no address and no user data",
		},
		ai_items: {
			kind: "none",
			why: "each AI item: its key (job, subject, versions, models), fact pack, verdict, published text, cost and the owner's correction; game data and the owner's own corrections, no fan's data; no user id stored (S176 AC 8)",
		},
		ai_rounds: {
			kind: "none",
			why: "each round of an AI item's verification loop: the draft, both checks' errors, tokens and cost; game data and the owner's own corrections, no fan's data; no user id stored (S176 AC 8)",
		},
		ai_failure_days: {
			kind: "none",
			why: "the UTC days whose AI failure report email went out (day, sent_at), S176 AC 6; no address and no user data",
		},
		patreon_snapshot: {
			kind: "none",
			why: "one row: the Patreon members snapshot read's paging cursor (Patreon's opaque page token), when it completed and how many members it kept (completed_at, member_count), until when a 429 asked BT to wait (not_before), and the status that refused it (refused_status) with a digest of the credentials it refused (refused_fingerprint: 16 hex characters of SHA-256 over the campaign id and token, neither recoverable from it), S298; counts, times and that digest, no member's data",
		},
	},
	/** Typed as every key of `UserProfile`, so adding a field without a label doesn't compile either. */
	userProfileFields: {
		uid: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		email: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		displayName: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		patreonUserId: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		role: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		entitlements: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		createdAt: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		updatedAt: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
	} satisfies Record<keyof UserProfile, DataLabel>,
	/**
	 * Directories under `functions/src/adapters/`: each is an outside service or
	 * a storage backend, and either sends or keeps personal data or doesn't.
	 */
	adapterDirectories: {
		ai: {
			kind: "none",
			why: "the AI providers (Anthropic, OpenAI, Google, Workers AI) and a stub, S176: requests carry BT's own game facts and fixed instructions, never a fan's data, and the adapters keep nothing",
		},
		cloudflare: {
			kind: "none",
			why: "the Workers runtime's WebSocket pieces for the live hub (S18); sockets carry public game state, no user identity, and nothing is kept",
		},
		fixtures: {
			kind: "none",
			why: "committed MLB fixtures and the dev sign-in provider; stores nothing of its own",
		},
		http: {
			kind: "none",
			why: "the public MLB Stats API; requests carry no user data",
		},
		// Logto (S116) holds each fan's email and account. Account deletion reaches it through the
		// identity links the users store holds: `deleteAccount` deletes each Logto link's account with
		// Logto's `IdentityAdmin` before the users store's own rows go (ADR-028).
		logto: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		memory: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		mock: {
			kind: "none",
			why: "staging's mock sign-in provider (S143): vouches for one fixed test account from constants, sends nothing anywhere and keeps nothing; the account it signs in lives in the users store like any other",
		},
		node: {
			kind: "none",
			why: "serves HTTP from Node; keeps nothing",
		},
		postgres: {
			kind: "personal",
			deletedBy: USERS_STORE,
		},
		// S298: reads BT's Patreon campaign members with the creator's token (the HTTP adapter) or hand-written answers
		// (the double); keeps nothing itself, and what it reads is kept in the snapshot, which this store deletes.
		patreon: {
			kind: "personal",
			deletedBy: PATREON_SNAPSHOT_STORE,
		},
	},
} satisfies Record<string, Record<string, DataLabel>>;

export type DataSection = keyof typeof DATA_CLASSIFICATION;

/**
 * Problems with a manifest section against what actually exists: names found
 * in source that have no label, `personal` labels whose `deletedBy` isn't a
 * registered store, and `retained` on anything but the deletion log. Empty means the section is complete.
 */
export function findUnlabeled(labels: Record<string, DataLabel>, found: string[], storeNames: string[]): string[]
{
	const problems = found.filter((name) => !(name in labels)).map((name) => `${name} is unlabeled`);
	for (const [name, label] of Object.entries(labels))
	{
		if (label.kind === "personal" && !storeNames.includes(label.deletedBy))
		{
			problems.push(`${name} is deleted by "${label.deletedBy}", which is not a registered store`);
		}
		if (label.kind === "retained" && !RETAINED_ALLOWED.includes(name))
		{
			problems.push(`${name} is labeled retained, which only the deletion log may be`);
		}
	}
	return problems;
}
