/**
 * The cron's pitch-type-results step and the pitch-types route's answer (S230 AC 3–6): BT's results by pitch type,
 * computed from the stored facts rather than downloaded from Savant (owner, 2026-11-28: "If we can compute it without
 * exorbitant cost, do that"), under the owner's cost rule ("For the computation ones though, I want to focus on
 * performance of the computation. I don't want to end up spending a ton on compute").
 *
 * For the current season (`servedSeason` over the seasons with pitch-type facts) each game has one row of its players'
 * totals before its date (owner, 2026-11-28: "Can we store the running totals with the game, not the player? Each game
 * could just have a running totals blob for the players in the game, which just requires one row per game"); an
 * earlier season's games get that season's full totals (owner, 2026-11-28: "Actually scratch that, use the season
 * total for earlier seasons with a callout at the top saying certain stats may be iffy"). Each run is the check and
 * S233's batch gate (two statements), and, only when due, one write: the daily pass or the today step.
 */
import type {
	GamePitchTypesResponse, PitchTypeAnswerKind, PitchTypeEntryResponse,
} from "@bt/domain/api-routes";
import { addDays } from "@bt/domain/calendar-date";
import { RECENT_GAME_RECHECK_DAYS } from "@bt/domain/past-finished";
import { pitchTypeRates } from "@bt/domain/pitch-type-facts";
import { PLAYER_FACTS_EXTRACTOR_VERSION } from "@bt/domain/player-facts";
import { mlbToday } from "@bt/domain/scoreboard-date";
import { servedSeason } from "@bt/domain/served-season";
import type {
	PitchTypeCheckReading, PitchTypePlayerTotals, PitchTypeResultsRepository, PitchTypeWriteResult, PlayerFactsRepository,
} from "@bt/ports";
import { factsBatchDue, PLAYER_FACTS_CLAIM_LEASE_MS } from "./player-facts.js";

/**
 * The most rows the check (statement 1) reads (S230 AC 5), at any season size, counted for what it reads: the two
 * candidate seasons' state rows (4: each season's `current` and `earlier`), the two seasons' facts lookups (2: each
 * one's newest `extracted_at`) and the sweep cursor (1); today's and yesterday's schedule days (2) and the newest
 * season's `max(season)` (1); and, for at most 20 games on each of today and yesterday, two keyed rows a game (today's
 * in `game_states` and `game_pitch_type_totals`, yesterday's in `game_states` and `player_facts_games`). Yesterday's
 * games are read by key, so a bulk re-extraction of older games never widens the read.
 */
export const PITCH_TYPE_CHECK_MAX_ROWS_READ = 4 + 2 + 1 + 2 + 1 + 2 * 2 * 20;

/** What a write's rows read are held against (S230 AC 5), counted from its own plan and result. */
export type PitchTypePassRows = {
	/** The pitch-type fact rows of every season it reads. */
	factRows: number;
	written: number;
	deleted: number;
	/** The schedule-day, `game_states` and state rows of the dates it covers. */
	coveredRows: number;
};

/**
 * The most rows the daily pass, or the today step, reads (S230 AC 5): 1.5 × (the pitch-type fact rows of every season it
 * reads + the rows it writes + the rows it deletes + the schedule-day, `game_states` and state rows of the dates it
 * covers). The half over covers each fact row's date (`player_facts_games`) and the players' latest teams
 * (`player_game_facts`, read only when a listed game isn't extracted).
 */
export const PITCH_TYPE_PASS_MAX_ROWS_READ = (rows: PitchTypePassRows): number => 1.5 * (rows.factRows + rows.written + rows.deleted + rows.coveredRows);

/**
 * The most entries (player, role, pitch type) an extracted game's row may hold (S230 AC 5): 2× those of a generated
 * late-season row, the last game of a 162-game season whose 22 batters have 10 pitch types each and 10 pitchers 6
 * (`IN`, `PO`, `SC` and `none` counted among them).
 */
export const PITCH_TYPE_EXTRACTED_ROW_MAX_ENTRIES = 2 * (22 * 10 + 10 * 6);

/**
 * The most entries a not-yet-extracted game's row may hold (S230 AC 5): 2× those of the same generated season's row for
 * a game its two teams haven't played yet, their players 50 a side (25 batters with 10 pitch types, 25 pitchers with 6).
 */
export const PITCH_TYPE_UNEXTRACTED_ROW_MAX_ENTRIES = 2 * 2 * (25 * 10 + 25 * 6);

/** The statements an idle run makes (S230 AC 5): the check and the gate; a due run makes one more. */
export const PITCH_TYPE_IDLE_STATEMENTS = 2;

export type PitchTypeResultsDeps = {
	pitchTypes: PitchTypeResultsRepository;
	/** S233's facts, for the batch gate (`factsBatchDue`). */
	playerFacts: Pick<PlayerFactsRepository, "gateReading">;
	now?: () => Date;
};

/** What one run did: which season it served, which write it made (none when idle) and that write's result. */
export type PitchTypeRunResult = {
	season: number;
	ran: "daily" | "today" | "none";
	statements: number;
	write?: PitchTypeWriteResult;
};

/** Whether S233's sweep has finished a pass at the current extractor version (the today step's precondition). */
function sweepFinished(reading: PitchTypeCheckReading): boolean
{
	return reading.passesFinished >= 1 && reading.passExtractorVersion === PLAYER_FACTS_EXTRACTOR_VERSION;
}

/**
 * One run of the pitch-type-results step (S230 AC 3–4): the check (statement 1), S233's gate for the current season with
 * its `current` state row (statement 2), then at most one write (statement 3):
 *
 * - **a run of the daily pass** when the gate answers due (a season with no state row is due at once, once the sweep has
 *   finished a pass and no game is claimed), or when a pass is unfinished (its state row holds a resume date) and the
 *   sweep has finished a pass at the current extractor version, without the gate's day: every kept game's row from the
 *   earliest date changed since the state row's watermark, or the resume date, for at most `PITCH_TYPE_PASS_MAX_DATES`
 *   dates toward today (or the season's last day), and, when the current season is `mlbToday`'s year, the year before's
 *   full totals when its facts changed since its own state row (so a change to them in the off-season waits for the next
 *   current-season pass);
 * - else **the today step** when the check finds today's rows of the current season due, the season has run its first
 *   pass, no pass is unfinished, and the sweep has finished a pass at the current extractor version: today's rows only.
 *
 * Every write uses the check's watermark (the current season's newest `extractedAt`) and the state rows it read, so a
 * run that lost a race, or that a claim made since holds back, changes nothing.
 */
export async function runPitchTypeResults(deps: PitchTypeResultsDeps): Promise<PitchTypeRunResult>
{
	const now = deps.now?.() ?? new Date();
	const today = mlbToday(now);
	const year = Number(today.slice(0, 4));
	const at = now.toISOString();
	const leaseAfter = new Date(now.getTime() - PLAYER_FACTS_CLAIM_LEASE_MS).toISOString();
	const reading = await deps.pitchTypes.check({
		today,
		year,
		leaseAfter,
	});
	const season = servedSeason(today, reading.newestFactsSeason === null ? [] : [reading.newestFactsSeason]);
	const state = reading.states.find((row) => row.season === season && row.kind === "current") ?? null;
	const gate = await factsBatchDue(deps.playerFacts, season, state && {
		watermark: state.watermark,
		ranAt: state.ranAt,
	}, now);
	const watermark = reading.newestExtractedAt[season] ?? null;
	const idle: PitchTypeRunResult = {
		season,
		ran: "none",
		statements: PITCH_TYPE_IDLE_STATEMENTS,
	};
	if (watermark === null) return idle;
	const unfinished = state?.resumeDate != null && sweepFinished(reading);
	if (gate.due || unfinished)
	{
		const earlierSeason = season === year ? year - 1 : null;
		const earlierWatermark = earlierSeason === null ? null : reading.newestExtractedAt[earlierSeason] ?? null;
		const earlierRead = reading.states.find((row) => row.season === earlierSeason && row.kind === "earlier") ?? null;
		const earlierDue = earlierSeason !== null && earlierWatermark !== null && (earlierRead === null || earlierWatermark > earlierRead.watermark);
		const write = await deps.pitchTypes.write({
			kind: "daily",
			season,
			year,
			today,
			at,
			watermark,
			leaseAfter,
			read: state,
			earlier: earlierDue ? {
				season: earlierSeason,
				watermark: earlierWatermark,
				read: earlierRead,
			} : null,
		});
		return {
			season,
			ran: "daily",
			statements: PITCH_TYPE_IDLE_STATEMENTS + 1,
			write,
		};
	}
	if (season === year && reading.todayDue && state !== null && state.resumeDate === null && sweepFinished(reading))
	{
		const write = await deps.pitchTypes.write({
			kind: "today",
			season,
			year,
			today,
			at,
			watermark,
			leaseAfter,
			read: state,
			earlier: null,
		});
		return {
			season,
			ran: "today",
			statements: PITCH_TYPE_IDLE_STATEMENTS + 1,
			write,
		};
	}
	return idle;
}

/**
 * A route's answer: its body and how long it may be kept: `settled` for one that can't change (the route sends
 * `PLAYER_DAILY_FIGURES_CACHE_CONTROL`), `pending` for one that may change soon (`PITCH_TYPES_PENDING_CACHE_CONTROL`, the
 * edge floor), or `changedAt` for a row a pass may still rewrite, kept for ADR-021's graduated lifetime from when its
 * numbers last changed (`edgeCacheControl` with `PITCH_TYPES_CACHE_LIFETIME_LADDER`, capped at the settled day).
 */
export type PitchTypeAnswer = {
	body: GamePitchTypesResponse;
	lifetime: "settled" | "pending" | { changedAt: string };
};

/** Each player's entries with their rates (`pitchTypeRates`, one role at a time, since usage reads the role's whole set). */
function withRates(players: readonly PitchTypePlayerTotals[]): GamePitchTypesResponse["players"]
{
	return players.map((player) =>
	{
		const entries: PitchTypeEntryResponse[] = [];
		for (const role of ["batter", "pitcher"] as const)
		{
			const ofRole = player.entries.filter((entry) => entry.role === role);
			const rates = pitchTypeRates(ofRole);
			ofRole.forEach((entry, i) => entries.push({
				...entry,
				rates: rates[i]!,
			}));
		}
		return {
			playerId: player.playerId,
			entries,
		};
	});
}

/**
 * A game's results by pitch type (S230 AC 6), or null when BT knows no such game (no state row, facts record or row):
 * the route answers that as `GET /api/v1/games/:gamePk` answers an unknown game. Decided in this order:
 *
 * - `before-game`: the game has a row (the current season's totals of its players before its date);
 * - `full-season`: a game of a season earlier than the served one, within S233's window, whose results by pitch type
 *   are stored and whose season's totals are written (its `earlier` state row): that season's totals for its players,
 *   which include the game shown and those after it;
 * - `unavailable`, with no players: anything else (no row yet, the next season before its first final game, a game of
 *   the year before never extracted, an earlier season's game before its totals are written, a game older than the
 *   window, a game that isn't regular season).
 *
 * Caching (the agent's reading, S230 review): `settled` for an answer that can't change: `full-season`, an
 * `unavailable` that is permanent (not regular season, or older than the window), and a row whose game is still dated
 * on its date, more than `RECENT_GAME_RECHECK_DAYS` (S212's re-check window) before today, computed from facts at least
 * as new as its game's own (its watermark): such a row changes only when an older game is re-extracted, or at the
 * season's turn (its season's rows are deleted and the game answers `full-season`), and is then served up to a day stale
 * (a known limit). A row dated before today inside that window, once its game is extracted, gets the graduated lifetime
 * from its `computedAt`, since a pass may still rewrite it. `pending`, anything else that may still change: a row dated
 * today, a row inside the window whose game isn't extracted yet (a late game: its row changes once it is), a row whose
 * game moved to another date or whose game's facts are newer than its watermark, and an `unavailable` that may yet get
 * a row. A listed game that never gets facts (cancelled) stays pending through the window, then settles (a known limit).
 */
export async function readGamePitchTypes(repo: PitchTypeResultsRepository, gamePk: number, now: Date): Promise<PitchTypeAnswer | null>
{
	const reading = await repo.gameReading(gamePk);
	const date = reading.totals?.officialDate ?? reading.stateDate ?? reading.record?.officialDate ?? null;
	if (date === null) return null;
	const today = mlbToday(now);
	const year = Number(today.slice(0, 4));
	const season = Number(date.slice(0, 4));
	const answer = (kind: PitchTypeAnswerKind, players: GamePitchTypesResponse["players"], lifetime: PitchTypeAnswer["lifetime"], before: string | null = null): PitchTypeAnswer => ({
		body: {
			gamePk,
			source: "bt",
			kind,
			season,
			before,
			players,
		},
		lifetime,
	});
	if (reading.totals !== null)
	{
		const row = reading.totals;
		const extractedAt = reading.record?.extractedAt ?? null;
		const settledBefore = addDays(today, -RECENT_GAME_RECHECK_DAYS);
		const mayChangeSoon = row.officialDate >= today || reading.stateDate !== row.officialDate || (extractedAt !== null && extractedAt > row.watermark)
			|| (row.officialDate >= settledBefore && reading.record?.extracted !== true);
		const lifetime = mayChangeSoon ? "pending" : row.officialDate < settledBefore ? "settled" : {
			changedAt: row.computedAt,
		};
		return answer("before-game", withRates(row.players), lifetime, row.officialDate);
	}
	const served = servedSeason(today, reading.newestFactsSeason === null ? [] : [reading.newestFactsSeason]);
	const permanent = (reading.listedType !== null && reading.listedType !== "R") || season < year - 1;
	if (!permanent && season < served && reading.record?.extracted === true && reading.earlierTotals)
	{
		return answer("full-season", withRates(await repo.seasonTotals(season, gamePk)), "settled");
	}
	return answer("unavailable", [], permanent ? "settled" : "pending");
}
