/**
 * The extras repair pass (S260 AC 4, #721, #619; AC 2's re-ask of marked games, #719): a cron job (`extras-repair` in
 * `worker.ts`) that fills in what stored games are missing beside MLB's feed, the uniforms (S101), the rule settings
 * (S100), the player of the game (S99) and the play metrics (S93), a game at a time, then stops costing anything but a
 * tick's two reads. Before it, a game stored before those stories shipped, or whose asks were lost (B720, #721), kept
 * none: the re-check covers only a game's first 7 days, and the backfill skips a game already stored as final.
 *
 * The owner's rule for work that computes (2026-11-28: "For the computation ones though, I want to focus on performance of
 * the computation. I don't want to end up spending a ton on compute"): the pace is held by the named constants below, and
 * its test counts every statement and MLB request of each kind of tick.
 */
import type {
	ExtrasHeld, ExtrasRepairGiveUpSource, ExtrasRepairSource,
} from "@bt/domain/extras-repair";
import type { LateAsks } from "@bt/domain/player-of-the-game";
import type { GameSnapshot } from "@bt/domain/types";
import {
	closeExtrasRepairDay, EXTRAS_REPAIR_LEASE_MS, extrasRepairExhausted, extrasRepairGivenUp, extrasToAsk, noteExtrasRepairAnswers,
} from "@bt/domain/extras-repair";
import { servedGame } from "./game-state.js";
import type { IngestDeps, LateAsker } from "./ingest.js";
import { askAndStoreOwed } from "./ingest.js";

/** Games the walk reads a tick (S260 AC 4: at most 20), in one statement that returns no document. */
export const EXTRAS_REPAIR_SCAN_PER_TICK = 20;

/** Games the pass asks MLB about a tick (S260 AC 4: at most 1), a marked game first: at most 4 requests a tick. */
export const EXTRAS_REPAIR_ASKS_PER_TICK = 1;

/**
 * The most database statements one tick makes (S260 AC 4), held by its test on the counting double. Measured there: 8
 * for a walk's game missing everything (the marked-game lookup, the cursor's claim-and-scan, the game's snapshot and
 * state reads, its schedule day for the pick's game type, the late write's snapshot and projection, the cursor's move)
 * and 7 for a marked game (its mark's clear in place of the scan and move). Two more when the play metrics bring the game
 * a win-probability line (`switchGameState`'s read and line write), so 10. A tick with no game to ask makes 2 or 3.
 */
export const EXTRAS_REPAIR_STATEMENTS_PER_TICK = 10;

/**
 * The walk's start (S260 AC 4): the date the story shipped. A game played after it is asked its extras by its own ingest
 * paths, after their write (AC 1), and a digest's game whose late asks were cut off is marked (AC 2), so the walk covers
 * the games stored before it, newest first.
 */
export const EXTRAS_REPAIR_CUTOFF = "2026-11-29";

/**
 * The prefix of the pass's failure log lines (`loggingAsker`). Its asks' limit is a digest's late asks' own
 * (`LATE_ASK_LIMIT_MS`, since nothing waits on them), so an ask that runs out logs as "late answers".
 */
const REPAIR_LIMIT_NAME = "extras repair";

/** What one tick did: the game it asked (null: none), whether that was a marked game, and whether the walk has ended. */
export type ExtrasRepairTick = {
	asked: number | null;
	marked: boolean;
	ended: boolean;
};

/**
 * One tick of the extras repair pass (S260 AC 4 and AC 2), run from `scheduled()` in its own `waitUntil` and database scope.
 *
 * 1. The marked-game lookup (`claimLateAsksOwed`, one statement on the partial index, oldest mark first): a game a digest
 *    marked because its after-response asks were cut off (AC 2) is asked first, within this tick's one ask, then its mark
 *    is cleared, whatever came, so a game MLB has nothing for is asked once more and never again. The claim moves the mark
 *    forward, so two racing ticks never ask it together, and a stop between the ask and the clear asks it at most once
 *    more, after `LATE_ASKS_CLAIM_LEASE_MS`. This keeps happening after the walk has ended.
 * 2. Otherwise the walk (`claimAndScan`, one statement): the cursor row claimed for `EXTRAS_REPAIR_LEASE_MS` with the next
 *    {@link EXTRAS_REPAIR_SCAN_PER_TICK} stored games before it, newest first from {@link EXTRAS_REPAIR_CUTOFF}, each's key,
 *    date, status and which extras it holds. The first game missing something it could have (`extrasToAsk`: the uniforms
 *    and rule settings while `askedExtraDue` says so, the pick while `playerOfTheGameExpected` holds and a side is missing,
 *    the play metrics while none are stored and the game is over) is asked, once, answered or not; the cursor moves past it
 *    and past the complete games before it (`move`, one statement, only while this tick's claim holds), so two racing
 *    ticks never ask one game, and a stop between the ask and the move asks it at most once more, after the lease.
 *    Each give-up source (all but the pick) is given up after `GIVE_UP_AFTER_DAYS` days of games in a row with no answer
 *    (`recordSourceDay`, as the backfill does, kept in the cursor's state). The walk ends when the cursor passes the oldest
 *    stored game, or every give-up source is given up and the cursor is before 2024, MLB's first season with a pick.
 *    After that a tick reads the cursor row and looks up the marked games, and does nothing more unless one is marked.
 *
 * Every ask is bounded (`LATE_ASK_LIMIT_MS`, logged when it runs out), a failed one logged; what came is written through
 * the late write a digest uses (`askAndStoreOwed`): a write that changes nothing stamps no version, and a changed past
 * game's game, day and digest URLs are purged (owed on failure). A game is never read whole unless it is the one asked.
 *
 * A database failure in a game's repair (its read, its late write) rejects the tick (the Worker logs the job's error;
 * nothing here catches it) and moves nothing: a marked game keeps its claimed mark and the walk its cursor, so the game is tried again once the
 * claim's lease runs out, and a blip costs minutes, never the owed asks. The risk (S260 review): a game that fails the
 * same way on every try (a document its projection can't be built from, say) is tried every lease for good, and while
 * it is the walk's next game the walk goes no further. Its failure line, repeated every few minutes, is the trace.
 *
 * **Cost.** MLB: at most 4 requests a tick ({@link EXTRAS_REPAIR_ASKS_PER_TICK} game: uniforms, rule settings, pick and
 * play metrics), so at most 5,760 a day by the cron's 1,440 ticks, reached only while the walk runs or games are marked;
 * beside the re-check's at most 7 a tick (10,080 a day, `recheckDueGame`), that is under 1.6 times the re-check's own
 * ceiling, and none once the walk has ended with nothing marked. Database: at most
 * {@link EXTRAS_REPAIR_STATEMENTS_PER_TICK} statements a tick, 2 once the walk has ended (the lookup and the cursor's
 * claim-and-scan, which then claims nothing), 3 for a tick whose games are all complete. No column holds a game's status
 * or extras, so the scan reads the `document` of each game it returns inside Postgres (never returning it), once each,
 * and no other game's (`extrasRepairScan`). A tick moves the cursor past the one game it asks and the complete games
 * before it, so while most games ahead still need asks a game's document is read by up to 20 ticks before the walk
 * passes it (the 20 the scan returns a tick, its width for runs of complete games); once a game is passed it is never
 * read again. Measured with `EXPLAIN (ANALYZE, BUFFERS)` on PGlite (the AC 4 test, 15 small stand-in games a day): the
 * scan is an index scan on `games_official_date` (backward from the cursor's day) that reads 30 rows (its 20 and the rest
 * of their two days, which the sort by gamePk within a day needs), unpacks 20 documents, each beside its `game_states`
 * row for its served status, and hits 8 shared buffers, at 2,430 games in 2.29 ms (the first run, cold) and at 4,860
 * games in 0.69 ms: the same rows and buffers at twice the games. With documents of production's size (400 games of
 * 205 KB stored, 316 KB as text), the scan hits 579 buffers in about 12.5 ms a tick, where reading the document once
 * per mention for every row the index read took 5,221 buffers and about 88 ms (S260 review). The marked-game lookup is
 * an index scan on `games_late_asks_owed` (1 row) and one on the key, 19 buffers, 0.39 and 0.13 ms; it reads only the
 * marked rows.
 */
export async function repairStoredExtras(deps: IngestDeps, cutoff: string = EXTRAS_REPAIR_CUTOFF): Promise<ExtrasRepairTick>
{
	const repair = deps.extrasRepair;
	const none: ExtrasRepairTick = {
		asked: null,
		marked: false,
		ended: false,
	};
	if (!repair) return none;
	const now = deps.now?.() ?? new Date();
	const mlb = loggingAsker(deps.mlb);
	const claimed = now.toISOString();
	const marked = await deps.games.claimLateAsksOwed(claimed);
	if (marked !== null)
	{
		// A failure here (the game's read, its late write) rejects the tick and leaves the mark at `claimed`: the game is
		// claimed again after `LATE_ASKS_CLAIM_LEASE_MS`, so a database blip costs a lease, not the owed asks (the risk of
		// a game that fails every time is in the comment above).
		await repairGame(deps, mlb, marked, () => false, now);
		// Only the mark this tick claimed: a digest that marked the game again since keeps its newer mark (S260 review).
		await deps.games.clearLateAsksOwed([marked], claimed);
		return {
			...none,
			asked: marked,
			marked: true,
		};
	}
	const until = new Date(now.getTime() + EXTRAS_REPAIR_LEASE_MS).toISOString();
	const scan = await repair.claimAndScan(now.toISOString(), until, cutoff, EXTRAS_REPAIR_SCAN_PER_TICK);
	if (!scan) return none;
	let { state } = scan.cursor;
	let position = {
		beforeDate: scan.cursor.beforeDate,
		beforeGamePk: scan.cursor.beforeGamePk,
	};
	let asked: number | null = null;
	let exhausted = false;
	for (const held of scan.games)
	{
		if (extrasRepairExhausted(state, held.officialDate))
		{
			exhausted = true;
			break;
		}
		const date = held.officialDate;
		const givenUp = (source: ExtrasRepairGiveUpSource) => extrasRepairGivenUp(state, source, date);
		position = {
			beforeDate: held.officialDate,
			beforeGamePk: held.gamePk,
		};
		if (extrasToAsk(held, undefined, givenUp).length === 0) continue;
		const answered = await repairGame(deps, mlb, held.gamePk, givenUp, now);
		state = noteExtrasRepairAnswers(state, date, answered, cutoff);
		asked = held.gamePk;
		break;
	}
	const ended = exhausted || (asked === null && scan.games.length < EXTRAS_REPAIR_SCAN_PER_TICK);
	if (ended) state = closeExtrasRepairDay(state, cutoff);
	if (!await repair.move(until, {
		...position,
		state,
	}, ended)) console.warn(`extras repair: the walk's claim lapsed before its cursor moved past ${position.beforeDate} ${position.beforeGamePk}; the next tick walks it again`);
	return {
		asked,
		marked: false,
		ended,
	};
}

/**
 * Asks MLB, once, what the stored game `gamePk` is missing and could have (`extrasToAsk` over the game as served, its pick's
 * game type read from its stored schedule day only when the pick may be due), each give-up source `givenUp` names left out,
 * and stores what came (`askAndStoreOwed`). Returns, per give-up source asked, whether MLB answered.
 *
 * A marked game is asked what it is missing now, not what its digest owed it: a game marked because the digest owed it
 * play metrics to replace ones carried over from an older feed (`lateAsksOwed`'s `playMetrics`) holds play metrics, so
 * none are asked and its mark is cleared without them. The re-check asks such a game again within its first 7 days
 * (`recheckDueGame`); after that it keeps the carried-over ones (S260 review).
 */
async function repairGame(
	deps: IngestDeps,
	mlb: LateAsker,
	gamePk: number,
	givenUp: (source: ExtrasRepairGiveUpSource) => boolean,
	now: Date,
): Promise<Partial<Record<ExtrasRepairGiveUpSource, boolean>>>
{
	const [snapshot] = await deps.games.getMany([gamePk]);
	if (!snapshot) return {};
	const [row] = await deps.gameStates.getMany([gamePk]);
	const held = heldOf(servedGame(snapshot, row ?? null, now));
	let asks = extrasToAsk(held, undefined, givenUp);
	if (asks.includes("playerOfTheGame"))
	{
		const day = await deps.schedules.getByDate(snapshot.officialDate);
		asks = extrasToAsk(held, day?.games.find((game) => game.gamePk === gamePk)?.gameType ?? null, givenUp);
	}
	if (asks.length === 0) return {};
	const owed = owedOf(asks);
	const game = await askAndStoreOwed(deps, mlb, snapshot, row ?? null, owed, now);
	const answered: Partial<Record<ExtrasRepairGiveUpSource, boolean>> = {};
	if (owed.uniforms) answered.uniforms = game?.uniforms !== undefined;
	if (owed.ruleSettings) answered.ruleSettings = game?.ruleSettings !== undefined;
	if (owed.playMetrics) answered.playMetrics = game?.playMetrics !== undefined;
	return answered;
}

/** What `ExtrasHeld` says of a stored game, read off the game as served (its status its state row's). */
function heldOf(game: GameSnapshot): ExtrasHeld
{
	return {
		gamePk: game.gamePk,
		officialDate: game.officialDate,
		codedGameState: game.status.codedGameState,
		uniforms: game.uniforms !== undefined,
		ruleSettings: game.ruleSettings !== undefined,
		pickMedia: game.playerOfTheGame?.media !== undefined,
		pickFan: game.playerOfTheGame?.fan !== undefined,
		playMetrics: game.playMetrics !== undefined,
	};
}

/** `extrasToAsk`'s list as the asks `askAndStoreOwed` makes. */
function owedOf(asks: readonly ExtrasRepairSource[]): LateAsks
{
	return {
		uniforms: asks.includes("uniforms"),
		ruleSettings: asks.includes("ruleSettings"),
		playerOfTheGame: asks.includes("playerOfTheGame"),
		playMetrics: asks.includes("playMetrics"),
	};
}

/**
 * The pass's asks with a failed request logged (S260 AC 4: "a failure is logged") before the bounded ask maps it to no
 * answer: which game, which extra and why, so a source that fails rather than answering none is seen.
 */
function loggingAsker(mlb: LateAsker): LateAsker
{
	const logged = <T>(what: string, gamePk: number, ask: Promise<T>): Promise<T> => ask.catch((error: unknown) =>
	{
		console.warn(`${REPAIR_LIMIT_NAME}: ${what} of game ${gamePk} failed: ${error instanceof Error ? error.message : String(error)}`);
		throw error;
	});
	return {
		fetchGameUniforms: (gamePk) => logged("uniforms", gamePk, mlb.fetchGameUniforms(gamePk)),
		fetchGameRuleSettings: (gamePk) => logged("rule settings", gamePk, mlb.fetchGameRuleSettings(gamePk)),
		fetchPlayerOfTheGame: (gamePk) => logged("player of the game", gamePk, mlb.fetchPlayerOfTheGame(gamePk)),
		fetchPlayMetrics: (gamePk) => logged("playMetrics", gamePk, mlb.fetchPlayMetrics(gamePk)),
	};
}
