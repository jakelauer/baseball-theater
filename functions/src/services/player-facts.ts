/**
 * The cron's player-facts step (S233 AC 5–7): each final game's per-player facts extracted once into
 * `player_game_facts` (`playerGameFacts`), so S237's rankings and S230's results by pitch type read a small table, never
 * every game document of a season. The owner's cost rule (2026-11-28: "For the computation ones though, I want to focus
 * on performance of the computation. I don't want to end up spending a ton on compute") shapes it: one due-and-claim
 * statement a run, which reads only keyed rows of a few dates (`PlayerFactsRepository.claimDueGames`); a document read
 * only to extract it, at most {@link PLAYER_FACTS_GAMES_PER_RUN} a run; and an idle run that is that one statement.
 *
 * Which games: final ones (`FINAL_STATUS_CODES`, from their shared state row, so a live game re-stored every few seconds
 * is never due) of today's season or the one before, first those of the last {@link PLAYER_FACTS_LOOKBACK_DAYS} dates,
 * else, through a cursor that walks back a date at a time and rests a week after each pass, every older one whose
 * stored version or extractor version moved on. A game that isn't regular season is recorded without facts; one of
 * unknown type is recorded, logged and retried a day later from its schedule day alone.
 */
import { addDays } from "@bt/domain/calendar-date";
import { GAME_RECHECK_CLAIM_LEASE_MS } from "@bt/domain/past-finished";
import { playerGamePitchTypeFacts } from "@bt/domain/pitch-type-facts";
import {
	factsGameTeams, factsGameType, PLAYER_FACTS_EXTRACTOR_VERSION, playerGameFacts,
} from "@bt/domain/player-facts";
import { mlbToday } from "@bt/domain/scoreboard-date";
import { FINAL_STATUS_CODES } from "@bt/domain/window";
import type {
	GameRepository, PlayerFactsClaimedGame, PlayerFactsDueQuery, PlayerFactsRepository,
} from "@bt/ports";

const MINUTE_MS = 60 * 1000;
const HOUR_MS = 60 * MINUTE_MS;
const DAY_MS = 24 * HOUR_MS;

/**
 * The recent dates searched first, before today: 2, so today and the two dates before it. That covers a game's ingest
 * window after its final and S103's last Savant pull, made when the game leaves it (`savantPullDue`), so a game re-stored
 * with Savant's figures after its final is extracted again from the recent dates.
 */
export const PLAYER_FACTS_LOOKBACK_DAYS = 2;

/** At most this many games are claimed, and so documents read, in one run. */
export const PLAYER_FACTS_GAMES_PER_RUN = 5;

/** How long a run's claim on a game holds: as long as a re-check's claim, which also reads and writes one game. */
export const PLAYER_FACTS_CLAIM_LEASE_MS = GAME_RECHECK_CLAIM_LEASE_MS;

/** How long a game whose extraction failed rests before a run tries it again (an hour). */
export const PLAYER_FACTS_RETRY_MS = HOUR_MS;

/** How long the sweep rests after finishing a pass, before walking back through the seasons again (a week). */
export const PLAYER_FACTS_SWEEP_INTERVAL_MS = 7 * DAY_MS;

/** How long a game of unknown type waits before its schedule day is read again (a day). */
export const PLAYER_FACTS_UNKNOWN_TYPE_RETRY_MS = DAY_MS;

/**
 * The most statements a run makes (S233 AC 6): the due-and-claim statement, then one read and one write a game (a
 * failed read's failure record takes the write's place). A write the database refuses is logged, and its game rested by
 * one more statement only while that still fits in this count; a game whose statements no longer fit, or a refused one
 * that can't be rested, is left claimed: a recent game is taken again after its lease, and one from the sweep's date,
 * like a failed one, on the sweep's next pass.
 */
export const PLAYER_FACTS_STATEMENTS_PER_RUN = 1 + 2 * PLAYER_FACTS_GAMES_PER_RUN;

/**
 * The most rows the due statement reads with nothing due (S233 AC 6): the lookback dates and today, and the sweep's
 * date, at most 20 games a date, each read in `games`, `game_states` and `player_facts_games`, plus the cursor row.
 * It doesn't grow with the season, since every read is through an index on a date or a key.
 */
export const PLAYER_FACTS_DUE_MAX_ROWS_READ = 3 * 20 * (PLAYER_FACTS_LOOKBACK_DAYS + 2) + 1;

/** A daily batch over the facts (S230's pass, S237's ranking) runs at most once in this long (a day). */
export const FACTS_BATCH_INTERVAL_MS = DAY_MS;

/**
 * The most rows the batch gate's statement reads (S233 AC 7): the newest extraction (one index row), the sweep's row,
 * one more for the claim read's end, and every claim inside its lease: at most {@link PLAYER_FACTS_GAMES_PER_RUN} a
 * run, one run a minute.
 */
export const FACTS_BATCH_GATE_MAX_ROWS_READ = 3 + PLAYER_FACTS_GAMES_PER_RUN * Math.ceil(PLAYER_FACTS_CLAIM_LEASE_MS / MINUTE_MS);

export type PlayerFactsDeps = {
	playerFacts: PlayerFactsRepository;
	/** The stored games, read one claimed game at a time (`getByPk`). */
	games: Pick<GameRepository, "getByPk">;
	now?: () => Date;
	/** `PLAYER_FACTS_EXTRACTOR_VERSION` unless a test raises it. */
	extractorVersion?: number;
};

/**
 * What one run did, game by game: extracted (with its rows), recorded without facts (and why), refused as not newer,
 * failed (rested), or deferred (left claimed when its statements no longer fit in {@link PLAYER_FACTS_STATEMENTS_PER_RUN}:
 * a recent game is taken again after its lease, one from the sweep's date on the sweep's next pass).
 */
export type PlayerFactsRunResult = {
	from: "recent" | "sweep" | "none";
	sweepMoved: boolean;
	games: { gamePk: number;
		outcome: "extracted" | "not-regular-season" | "unknown-type" | "failed" | "refused" | "deferred";
		rows?: number; }[];
};

/**
 * The due statement's inputs for a run at `now` (S233 AC 5): the recent dates are `mlbToday` and the
 * {@link PLAYER_FACTS_LOOKBACK_DAYS} before it; the sweep starts the day before them and ends at January 1 of the year
 * before today's, which is also the oldest date a candidate may have.
 */
export function playerFactsDueQuery(now: Date, extractorVersion = PLAYER_FACTS_EXTRACTOR_VERSION): PlayerFactsDueQuery
{
	const today = mlbToday(now);
	const at = now.getTime();
	const recentFrom = addDays(today, -PLAYER_FACTS_LOOKBACK_DAYS);
	return {
		at: now.toISOString(),
		recentFrom,
		recentTo: today,
		sweepEdge: addDays(recentFrom, -1),
		seasonFloor: `${Number(today.slice(0, 4)) - 1}-01-01`,
		finalCodes: FINAL_STATUS_CODES,
		extractorVersion,
		limit: PLAYER_FACTS_GAMES_PER_RUN,
		leaseAfter: new Date(at - PLAYER_FACTS_CLAIM_LEASE_MS).toISOString(),
		retryAfter: new Date(at - PLAYER_FACTS_RETRY_MS).toISOString(),
		unknownRetryBefore: new Date(at - PLAYER_FACTS_UNKNOWN_TYPE_RETRY_MS).toISOString(),
		restUntil: new Date(at + PLAYER_FACTS_SWEEP_INTERVAL_MS).toISOString(),
	};
}

/**
 * The record fields every write of a claimed game shares. Its teams come from its schedule day's listing
 * (`factsGameTeams`), since a game that isn't extracted is recorded without its document: this reads AC 5's "reads a
 * game's document only to extract it" over its "both team ids (from the snapshot)" for those records. An extracted
 * game's write overrides them from the snapshot it reads.
 */
function recordOf(game: PlayerFactsClaimedGame, at: string, extractorVersion: number)
{
	return {
		gamePk: game.gamePk,
		season: Number(game.officialDate.slice(0, 4)),
		officialDate: game.officialDate,
		...factsGameTeams(game.gamePk, game.dayGames),
		statusCode: game.statusCode,
		version: game.version,
		extractorVersion,
		at,
	};
}

/**
 * One run of the player-facts step: the due-and-claim statement, then for each claimed game its type (as recorded, else
 * from its schedule day, `factsGameType`); a regular-season game's document read and its facts and results by pitch type
 * (S230 AC 2, `playerGamePitchTypeFacts`) extracted and stored in one write; any other recorded without facts (an
 * unknown type logged and rested a day) without reading its document.
 * A game whose document can't be read or extracted, or whose write the database refuses (a row it can't hold), keeps
 * its old facts, is logged with the reason and rests for {@link PLAYER_FACTS_RETRY_MS}; the run goes on with the next
 * game. The run never makes more than {@link PLAYER_FACTS_STATEMENTS_PER_RUN} statements: a game that no longer fits,
 * or a refused one whose failure record doesn't, is left claimed; a recent game is taken again after its lease, and one
 * from the sweep's date, like a failed one, on the sweep's next pass. A failure of the due-and-claim statement, or of
 * any failure record, rejects the run (the Worker logs the job's error), and the claims it made lapse with their lease.
 */
export async function extractDuePlayerFacts(deps: PlayerFactsDeps): Promise<PlayerFactsRunResult>
{
	const now = deps.now?.() ?? new Date();
	const at = now.toISOString();
	const extractorVersion = deps.extractorVersion ?? PLAYER_FACTS_EXTRACTOR_VERSION;
	const claim = await deps.playerFacts.claimDueGames(playerFactsDueQuery(now, extractorVersion));
	let statements = 1;
	const result: PlayerFactsRunResult = {
		from: claim.from,
		sweepMoved: claim.sweepMoved,
		games: [],
	};
	// When a game left claimed is taken again: the cursor moves past the sweep's date while it is claimed.
	const retaken = claim.from === "sweep" ? "taken again on the sweep's next pass" : "taken again after its lease";
	for (const game of claim.games)
	{
		const gameType = game.recordedType ?? factsGameType(game.gamePk, game.dayGames);
		// A regular-season game takes a read and a write; any other, the write alone.
		if (statements + (gameType === "R" ? 2 : 1) > PLAYER_FACTS_STATEMENTS_PER_RUN)
		{
			console.warn(`player facts: game ${game.gamePk} (${game.officialDate}) left claimed: no statements left in this run; ${retaken}`);
			result.games.push({
				gamePk: game.gamePk,
				outcome: "deferred",
			});
			continue;
		}
		// Set as the write starts: a throw after it is the database refusing the write, not a failed read.
		let writing = false;
		try
		{
			if (gameType !== "R")
			{
				if (gameType === null) console.warn(`player facts: game ${game.gamePk} (${game.officialDate}) has no known game type; recorded without facts, retried in a day`);
				statements++;
				writing = true;
				const written = await deps.playerFacts.replaceGameFacts({
					...recordOf(game, at, extractorVersion),
					gameType,
					facts: [],
					pitchTypeFacts: [],
					rest: gameType === null,
				});
				result.games.push({
					gamePk: game.gamePk,
					outcome: !written ? "refused" : gameType === null ? "unknown-type" : "not-regular-season",
				});
				continue;
			}
			statements++;
			const snapshot = await deps.games.getByPk(game.gamePk);
			if (snapshot === null) throw new Error("no stored document");
			const facts = playerGameFacts(snapshot);
			// S230 AC 2: its results by pitch type, from the same document, in the same write: no extra read or statement.
			const pitchTypeFacts = playerGamePitchTypeFacts(snapshot);
			statements++;
			writing = true;
			const written = await deps.playerFacts.replaceGameFacts({
				...recordOf(game, at, extractorVersion),
				version: snapshot.version,
				homeTeamId: snapshot.teams.home.id,
				awayTeamId: snapshot.teams.away.id,
				gameType,
				facts,
				pitchTypeFacts,
				rest: false,
			});
			result.games.push({
				gamePk: game.gamePk,
				outcome: written ? "extracted" : "refused",
				rows: facts.length,
			});
		}
		catch (error)
		{
			const reason = error instanceof Error ? error.message : String(error);
			// A failed read (or extraction) records its failure in the write's place, kept for it above; a refused write
			// needs one more statement, made only while it fits.
			if (writing && statements + 1 > PLAYER_FACTS_STATEMENTS_PER_RUN)
			{
				console.warn(`player facts: game ${game.gamePk} (${game.officialDate}) not ${gameType === "R" ? "extracted" : "recorded"}: ${reason}; left claimed (no statements left in this run), ${retaken}`);
				result.games.push({
					gamePk: game.gamePk,
					outcome: "deferred",
				});
				continue;
			}
			console.warn(`player facts: game ${game.gamePk} (${game.officialDate}) not ${gameType === "R" ? "extracted" : "recorded"}: ${reason}; retried in an hour`);
			statements++;
			await deps.playerFacts.failGame(game.gamePk, at, gameType);
			result.games.push({
				gamePk: game.gamePk,
				outcome: "failed",
			});
		}
	}
	return result;
}

/** A daily batch's own state, kept by the batch (S230, S237): the facts watermark it last ran at, and when. Null before its first run. */
export type FactsBatchState = {
	watermark: string | null;
	ranAt: string;
} | null;

/** The gate's answer: whether to run, and the watermark to store once the batch has run. */
export type FactsBatchGate = {
	due: boolean;
	watermark: string | null;
};

/**
 * Whether a daily batch over the player facts should run for `season` (S233 AC 7; S230's daily pass and S237's ranking
 * both ask it, so they hold to one rule), in one statement (`gateReading`): due only when the season's newest
 * extraction is newer than the batch's watermark, at most once per {@link FACTS_BATCH_INTERVAL_MS}, once the sweep has
 * finished a pass at the current extractor version (so a raised version's re-extraction is complete first), and not while
 * a game of the season is claimed inside its lease (a run mid-write). A resting or still-due game never holds it back,
 * and a live claim for no longer than its lease.
 */
export async function factsBatchDue(playerFacts: Pick<PlayerFactsRepository, "gateReading">, season: number, state: FactsBatchState, now: Date): Promise<FactsBatchGate>
{
	const reading = await playerFacts.gateReading(season, new Date(now.getTime() - PLAYER_FACTS_CLAIM_LEASE_MS).toISOString());
	const not = {
		due: false,
		watermark: state?.watermark ?? null,
	};
	if (reading.passExtractorVersion !== PLAYER_FACTS_EXTRACTOR_VERSION || reading.passesFinished < 1 || reading.claimed) return not;
	if (reading.newestExtractedAt === null) return not;
	if (state !== null && now.getTime() - Date.parse(state.ranAt) < FACTS_BATCH_INTERVAL_MS) return not;
	if (state?.watermark != null && reading.newestExtractedAt <= state.watermark) return not;
	return {
		due: true,
		watermark: reading.newestExtractedAt,
	};
}
