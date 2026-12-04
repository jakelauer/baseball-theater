/**
 * The game backfill (S122; owner, 2026-11-07: "I want idempotent functionality that hydrates
 * every game between two dates"): walks the days from `to` back to `from`, newest first, and
 * stores each day the way ingest does — its schedule day (`storeSchedule`) and each final game
 * through `ingestGame`'s version-guarded write (ADR-022) — so the data it leaves is the same
 * Postgres rows the app reads locally and that a production run would write to Neon.
 *
 * It is resumable without a progress file: a day is **complete** when its stored schedule day
 * is settled (`isScheduleDaySettled`: every game settled, and an empty day only once MLB's
 * today is past it) and every final game is stored, final, with a current projection. A complete day asks MLB nothing and writes nothing, so a second run, or
 * a run after a stop, goes straight to the first incomplete day. A settled day stored before S167,
 * with a game lacking its `gameType` (`scheduleDayLacksGameType`), is fetched and re-stored once
 * in a run, so its month answer can say whether it was regular season; it then counts as complete
 * in that run whatever MLB sent, or when its request fails (its stored games carry on through the
 * finals and repair steps), so it never holds the run's other work back. A game whose projection fell
 * behind its snapshot (a stop between `storeGame`'s two writes) is repaired from the stored
 * snapshot. The only state outside the database is each extra source's counted stretches and
 * (S292) the days a re-map has finished ({@link ResumeStore}, AC 8).
 *
 * The game's five extra sources — content (videos and recap), play metrics, the GraphQL game content, the uniforms each
 * team wore (S101) and the rules it was played under (S100) — exist only for recent games, so each is asked on its own
 * and given up after {@link GIVE_UP_AFTER_DAYS} consecutive failed days of games (`recordSourceDay`). The uniforms and the
 * rule settings are each asked only while `askedExtraDue` says so (none stored), bounded by `PLAY_METRICS_LIMIT_MS`
 * (`askGameUniforms`, `askGameRuleSettings`), and the game is then written through `ingestGame` without `mlb`, so the
 * write asks nothing more: a day of games MLB lists none for costs one request per game for each, until that source is
 * given up. The live
 * feed is never given up: a game whose feed fails leaves its day incomplete for the next run, and
 * its reason is logged (#359).
 *
 * A fourth ask, MLB's player of the game (S99), is made once per due game (the feed's `playerOfTheGameDue`) that isn't
 * already stored as final, bounded by `PLAY_METRICS_LIMIT_MS` (`withAskedPlayerOfTheGame`). It is not one of the extra
 * sources above: `recordSourceDay` neither counts it nor gives it up, so a feed that keeps failing costs one bounded
 * wait per due game on every backfilled day. A game already stored as final is skipped as complete, so the backfill never
 * gives a game stored before S99, S100 or S101 shipped its pick, rule settings or uniforms, nor one whose asks were lost its
 * play metrics: the extras repair pass (`repairStoredExtras` in `extras-repair.ts`, S260 AC 4, the cron's `extras-repair`
 * job) is the repair for the games it skips as stored finals (#619, #721), walking the stored games once, newest first.
 *
 * A day's games are all fetched first, its source answers counted and saved, and only then
 * are its games written. A stop after the save re-fetches the day's games on resume but can't
 * count the day twice (`recordSourceDay` skips a day it has counted); a stop before it leaves
 * the games unwritten, so the resume fetches and counts them, where writing first would leave
 * stored games the resume skips, with their answers never counted. A day is counted once,
 * from the games fetched that run: if only some of its feeds succeed, the day is counted from
 * those, and the rest, fetched by a later run, don't count toward the streak. A run that
 * continues or touches an earlier run's counted days joins their streak; a run over dates that
 * don't (a newer range, or an older one) counts a streak of its own, so it can give a source up
 * again without continuing an unrelated streak.
 *
 * **Re-map** (S292, `deps.remap`, the command's `--remap`; owner, 2026-12-01: "I thought we planned to recover all of the
 * change events over time historically"): a game stored as final is otherwise never asked again, so a mapper change
 * (S292's automatic balls and strikes) never reaches the games BT already holds. With it, each final game already stored
 * on a day not yet re-mapped is fetched again, its live feed only ({@link remapGame}: no extra source is asked, so no
 * give-up streak is counted, and no player of the game), mapped by the current mapper, and written over the stored game
 * with every stored extra kept, through `ingestGame`'s version-guarded write (ADR-022): a game the feed now maps
 * differently gets a new version (and S233's sweep re-extracts it, its version being newer than its extracted one), a
 * game it maps the same is not rewritten. The pace is the command's (one feed request per stored final game, none for a
 * stored, settled schedule day). The days a re-map has finished are kept in the resume state under
 * {@link BACKFILL_REMAP_VERSION}, so a stopped run resumes at the first day not re-mapped and a second run asks nothing;
 * a day where a stored game's feed failed is not kept (its stored game stays as it was, the failure is logged), so the
 * next run asks again. A feed that is not final, or has no plays where the stored game has some, is treated as failed
 * too (the stored game is kept, the reason is logged), so a game whose feed stays that way is fetched again on every
 * run, with every stored final game of its day, one request each. The finished days are saved every
 * {@link REMAP_SAVE_EVERY_DAYS} days and when the run ends. Raising the constant re-maps every day once more after a
 * later mapper change.
 */
import type { SourceStreak } from "@bt/domain/backfill";
import type {
	GameGraphContent, GamePlayMetrics, GameRuleSetting, GameSnapshot, GameUniforms, ScheduleDay,
} from "@bt/domain/types";
import type { Unversioned } from "@bt/domain/versioning";
import {
	backfillDays, GIVE_UP_AFTER_DAYS, isScheduleDaySettled, isSourceGivenUp, recordSourceDay, scheduleDayLacksGameType, sourceGivenUpAt,
} from "@bt/domain/backfill";
import { askedExtraDue } from "@bt/domain/player-of-the-game";
import { mlbToday } from "@bt/domain/scoreboard-date";
import { isFinalStatus, normalizeStatusCode } from "@bt/domain/window";
import type {
	GameEditorial, GameProjectionRepository, GameRepository, GameStateRepository, MlbGameSources, ScheduleRepository,
} from "@bt/ports";
import { assembleGame } from "../mappers/game-extras.js";
import { LIVE_FEED_FIELDS } from "../mappers/live.js";
import { withGameRuleSettings } from "../mappers/rule-settings.js";
import { withGameUniforms } from "../mappers/uniforms.js";
import { readJoinedScheduleDay, scheduleDayWindowMode } from "./game-state.js";
import {
	askGameRuleSettings, askGameUniforms, withAskedPlayerOfTheGame,
} from "./player-of-the-game.js";
import {
	ingestGame, repairProjection, storeSchedule, unversionedGame,
} from "./ingest.js";

/** The extra sources a game is hydrated from beside its live feed, each given up on its own. */
export const EXTRA_SOURCES = ["content", "playMetrics", "graphContent", "uniforms", "ruleSettings"] as const;
/** One of {@link EXTRA_SOURCES}: the key each source's counted stretches are kept under in {@link BackfillState}. */
export type ExtraSource = (typeof EXTRA_SOURCES)[number];

/**
 * The re-map's version (S292): the days a `--remap` run has finished are kept under it ({@link BackfillState}'s
 * `remap`), so a later mapper change that stored games need re-mapping for raises it, and every day is re-mapped once
 * more. 1 since S292 (the at-bats' automatic balls and strikes).
 */
export const BACKFILL_REMAP_VERSION = 1;

/**
 * How many re-mapped days are kept between saves of the resume state (S292). A full-history `--remap` run is about 22,000
 * days, and saving the whole list after every day rewrote a file growing by a day each time (quadratic writes). The list
 * is saved every this many days and once more when the run ends, stops or throws, so a crash that skips even that loses
 * at most this many days less one: they are re-mapped again, one feed request each, and the version guard writes nothing
 * for a game the feed maps as before.
 */
export const REMAP_SAVE_EVERY_DAYS = 30;

/**
 * What a resumed run needs that the database doesn't hold: each extra source's counted stretches, and (S292) the days
 * a re-map has finished, under the {@link BACKFILL_REMAP_VERSION} they were re-mapped at (absent until a re-map runs).
 */
export type BackfillState = {
	sources: Partial<Record<ExtraSource, SourceStreak>>;
	remap?: { version: number;
		days: string[]; };
};

/** Where {@link BackfillState} is kept between runs (a file per database, `backfill-state.ts`). */
export interface ResumeStore
{
	load(): Promise<BackfillState>;
	save(state: BackfillState): Promise<void>;
}

/**
 * What the walk reads and writes: MLB's game sources (the paced HTTP client in the command, a
 * fake in tests), the same repositories ingest writes, and the resume store. Everything else
 * is optional and only steers or reports the walk.
 */
export type BackfillDeps = {
	mlb: MlbGameSources;
	schedules: ScheduleRepository;
	games: GameRepository;
	projections: GameProjectionRepository;
	/** Each game's one stored state (S150): written through ingest's switch, read into the joined day. */
	gameStates: GameStateRepository;
	state: ResumeStore;
	now?: () => Date;
	/** Called with each day before its first request, so the pacer can pick that day's gap. */
	pace?: (day: string) => void;
	/** Progress lines (AC 9). */
	log?: (line: string) => void;
	/** Stops the walk before the next day; the day in progress finishes first. */
	signal?: AbortSignal;
	/** S292: re-map each final game already stored on a day not yet re-mapped (the module comment's **Re-map**). */
	remap?: boolean;
};

/** What a run did, for the command's summary and the tests: counts, days left, sources given up. */
export type BackfillResult = {
	/** Days visited (off-season days are never visited). */
	days: number;
	/** Days that were already complete and asked MLB nothing. */
	alreadyComplete: number;
	/** Games written this run. */
	gamesStored: number;
	/** Projections repaired from their stored snapshot. */
	repaired: number;
	/** S292: stored games a re-map rewrote (their feed now maps differently); counted in `gamesStored` too. */
	remapped: number;
	/** Days left incomplete, for the next run: unsettled games, or a schedule or feed MLB didn't serve. */
	incomplete: string[];
	/** Each given-up source and the newest day it was given up at (it is skipped on that day and every older one). */
	givenUp: Partial<Record<ExtraSource, string>>;
	/** Whether the walk stopped early (`signal`). */
	stopped: boolean;
};

function isFinalSummary(summary: ScheduleDay["games"][number]): boolean
{
	return isFinalStatus(normalizeStatusCode(summary.status.codedGameState));
}

/** One extra source's answer: the value, or null when it failed or had nothing. */
async function ask<T>(asked: boolean, call: () => Promise<T | null>): Promise<T | null>
{
	if (!asked) return null;
	try
	{
		return await call();
	}
	catch
	{
		return null;
	}
}

/**
 * Why a game's feed or a schedule day failed, in one short line for the progress log (#359): a parser's error
 * (zod's `issues`) names each distinct field path it rejected, indices collapsed, so a feed with
 * a hundred bad hits reads as one path; any other error is its message.
 */
function failureReason(error: unknown): string
{
	const issues = (error as { issues?: { path: (string | number)[];
		message: string; }[]; } | null)?.issues;
	if (!Array.isArray(issues)) return error instanceof Error ? error.message : String(error);
	const distinct = [...new Set(issues.map((issue) => `${issue.path.map((part) => typeof part === "number" ? "*" : part).join(".")}: ${issue.message}`))];
	return distinct.join("; ");
}

/**
 * What one game's fetch came to, for the day's tally. A fetched game is not yet written: the
 * day's answers are saved first (see the module comment), then {@link ingestGame} writes it.
 */
type GameOutcome =
	| { kind: "unchanged" | "repaired" }
	| { kind: "feedFailed";
		reason: string;
		/** S292: the feed of a stored game being re-mapped, so its day isn't kept as re-mapped. */
		remap?: true;
		/** S292: the re-mapped game's projection was repaired before its feed failed or was refused. */
		repaired?: boolean; }
	| { kind: "remapped";
		game: Unversioned<GameSnapshot>;
		feedTime?: string;
		repaired: boolean; }
	| { kind: "fetched";
		game: Unversioned<GameSnapshot>;
		/** The feed's own time (S150 AC 2), handed to the game-state switch beside the game. */
		feedTime?: string;
		answered: Partial<Record<ExtraSource, boolean>>; };

/**
 * S292: one stored final game re-mapped. Its projection is repaired first if it fell behind (as a skipped stored final's
 * is), then its live feed alone is fetched (`fetchGameFeed`) and laid over the stored game: every field the feed maps is
 * the feed's ({@link LIVE_FEED_FIELDS}), and everything else (highlights and recap, play metrics, video play refs and related articles, uniforms,
 * rule settings, player of the game, Savant data, `suspendedAt`, `windowMode`) is the stored game's, as stored. Not
 * `assembleGame` (with no editorial it gives `highlights: []`) nor `keepStoredExtras` alone (it keeps only some extras).
 * The caller writes the result through `ingestGame`, so a game the feed maps as before is not rewritten. A failed feed
 * leaves the stored game as it is, and so does a feed that would lose it: one whose status is not final, or with no
 * plays where the stored game has some (a game with none, as MLB keeps for the oldest games, is re-mapped as usual).
 */
async function remapGame(deps: BackfillDeps, stored: GameSnapshot, fetchedAt: string): Promise<GameOutcome>
{
	const repaired = await repairProjection(deps, stored);
	let feed;
	try
	{
		feed = await deps.mlb.fetchGameFeed(stored.gamePk);
	}
	catch (error)
	{
		return {
			kind: "feedFailed",
			reason: failureReason(error),
			remap: true,
			repaired,
		};
	}
	const refused = !isFinalStatus(normalizeStatusCode(feed.game.status.codedGameState))
		? `its feed is not final (status ${feed.game.status.codedGameState})`
		: feed.game.plays.length === 0 && stored.plays.length > 0 ? `its feed has no plays where ${stored.plays.length} are stored` : null;
	if (refused !== null) return {
		kind: "feedFailed",
		reason: `${refused}; the stored game is kept`,
		remap: true,
		repaired,
	};
	const mapped = Object.fromEntries(LIVE_FEED_FIELDS.map((field) => [field, feed.game[field]])) as Pick<GameSnapshot, (typeof LIVE_FEED_FIELDS)[number]>;
	return {
		kind: "remapped",
		game: {
			...unversionedGame(stored),
			...mapped,
			fetchedAt,
		},
		...feed.feedTime !== undefined && {
			feedTime: feed.feedTime,
		},
		repaired,
	};
}

/**
 * Fetches one final game: from the store when it is already there and final (repairing its
 * projection if it fell behind; with `remap`, S292, fetched again by {@link remapGame}), else from MLB, asking each
 * extra source not given up for `day`.
 */
async function fetchGame(deps: BackfillDeps, gamePk: number, asking: Record<ExtraSource, boolean>, fetchedAt: string, windowMode: ScheduleDay["windowMode"], remap: boolean): Promise<GameOutcome>
{
	const stored = await deps.games.getByPk(gamePk);
	if (stored && isFinalStatus(normalizeStatusCode(stored.status.codedGameState)))
	{
		if (remap) return remapGame(deps, stored, fetchedAt);
		return {
			kind: await repairProjection(deps, stored) ? "repaired" : "unchanged",
		};
	}
	let feed;
	try
	{
		feed = await deps.mlb.fetchGameFeed(gamePk);
	}
	catch (error)
	{
		return {
			kind: "feedFailed",
			reason: failureReason(error),
		};
	}
	// S101, S100: decided first, so a game whose uniforms or rule settings are already stored (stored in play) is neither
	// asked that extra nor counted for it.
	const askUniforms = asking.uniforms && askedExtraDue("uniforms", stored, feed.game.status.codedGameState);
	const askRuleSettings = asking.ruleSettings && askedExtraDue("ruleSettings", stored, feed.game.status.codedGameState);
	const [editorial, playMetrics, graph, uniforms, ruleSettings] = await Promise.all([
		ask<GameEditorial>(asking.content, () => deps.mlb.fetchGameEditorial(gamePk)),
		ask<GamePlayMetrics>(asking.playMetrics, () => deps.mlb.fetchPlayMetrics(gamePk)),
		ask<GameGraphContent>(asking.graphContent, () => deps.mlb.fetchGameGraphContent(gamePk)),
		ask<GameUniforms>(askUniforms, () => askGameUniforms(deps.mlb, gamePk)),
		ask<GameRuleSetting[]>(askRuleSettings, () => askGameRuleSettings(deps.mlb, gamePk)),
	]);
	// S99: a game due a player of the game (the feed says so) is asked once, bounded. There is no stored pick to keep:
	// only a game not already stored as final is fetched here (a final one stored before S99 gets its pick from the extras
	// repair pass, `repairStoredExtras`, S260).
	const { game: picked } = await withAskedPlayerOfTheGame(deps.mlb, {
		game: withGameRuleSettings(withGameUniforms(assembleGame(feed.game, editorial, playMetrics, graph), uniforms), ruleSettings),
		...feed.playerOfTheGameDue && {
			playerOfTheGameDue: true,
		},
	}, undefined);
	const game = {
		...picked,
		fetchedAt,
		windowMode,
	};
	const answered: Partial<Record<ExtraSource, boolean>> = {};
	if (asking.content) answered.content = editorial !== null;
	if (asking.playMetrics) answered.playMetrics = playMetrics !== null;
	if (asking.graphContent) answered.graphContent = graph !== null;
	if (askUniforms) answered.uniforms = uniforms !== null;
	if (askRuleSettings) answered.ruleSettings = ruleSettings !== null;
	return {
		kind: "fetched",
		game,
		...feed.feedTime !== undefined && {
			feedTime: feed.feedTime,
		},
		answered,
	};
}

/**
 * Hydrates every game from `to` back to `from` (both included; `from` clamped to 1901-04-18,
 * the off-season skipped, `backfillDays`). Safe to stop and run again: see the module comment.
 */
export async function runBackfill(deps: BackfillDeps, range: { from: string;
	to: string; }): Promise<BackfillResult>
{
	const log = deps.log ?? (() => undefined);
	// The game writes get no `mlb`: each game's uniforms and rule settings were asked (or given up) in its fetch, so
	// `ingestGame` asks none.
	const { mlb: _askedInFetch, ...writes } = deps;
	const state = await deps.state.load();
	const result: BackfillResult = {
		days: 0,
		alreadyComplete: 0,
		gamesStored: 0,
		repaired: 0,
		remapped: 0,
		incomplete: [],
		givenUp: {},
		stopped: false,
	};
	for (const source of EXTRA_SOURCES)
	{
		const givenUpAt = sourceGivenUpAt(state.sources[source]);
		if (givenUpAt) result.givenUp[source] = givenUpAt;
	}

	// S292: the days a re-map at this version has finished; another version's are re-mapped again. Finished days are
	// saved every REMAP_SAVE_EVERY_DAYS days and at the run's end, stop or thrown error, never after each day.
	const remapped = new Set(state.remap?.version === BACKFILL_REMAP_VERSION ? state.remap.days : []);
	let unsavedRemapped = 0;
	const saveRemapped = async () =>
	{
		if (unsavedRemapped === 0) return;
		state.remap = {
			version: BACKFILL_REMAP_VERSION,
			days: [...remapped].sort(),
		};
		await deps.state.save(state);
		// Reset only once saved, so a failed save leaves the days for the next save (the error path's among them).
		unsavedRemapped = 0;
	};

	try
	{
		for (const day of backfillDays(range.from, range.to))
		{
			if (deps.signal?.aborted)
			{
				result.stopped = true;
				break;
			}
			result.days++;
			deps.pace?.(day);
			const now = deps.now?.() ?? new Date();
			const today = mlbToday(now);
			let complete = true;

			// The stored day is enough when it is settled and every game carries its type; otherwise
			// MLB is asked again. An untyped settled day (stored before S167) is asked once here; the
			// version guard lets its new types through, and it counts as complete whatever MLB sent, or
			// with its stored games when the request fails.
			// The joined day (S150 AC 6): each game's status from its one stored state, since the stored day has none; a
			// listing whose game moved to another day counts as settled (`moved`).
			let held = await readJoinedScheduleDay(deps, day, now);
			let scheduleDay = held?.served ?? null;
			const settled = () => held !== null && isScheduleDaySettled(held.served, today, held.moved);
			let askedMlb = false;
			// Games MLB's schedule calls final this run. A game whose one stored state says otherwise (written in play,
			// and the switch then hands it to the feed, S150) is fetched too, so its feed's final mends it.
			const fetchedFinals = new Set<number>();
			if (!scheduleDay || !settled() || scheduleDayLacksGameType(scheduleDay))
			{
				askedMlb = true;
				try
				{
					const fetched = await deps.mlb.fetchSchedule(day);
					for (const game of fetched.games) if (isFinalSummary(game)) fetchedFinals.add(game.gamePk);
					scheduleDay = await storeSchedule(deps, {
						...fetched,
						fetchedAt: now.toISOString(),
						windowMode: await scheduleDayWindowMode(deps, fetched, now),
					});
					held = await readJoinedScheduleDay(deps, day, now);
				}
				catch (error)
				{
					const reason = failureReason(error);
					// Only a missing or unsettled day waits for the next run. A settled day asked only for its
					// game types (stored before S167) carries on with what is stored, so its finals and any
					// projection repair still run (S122 AC 4; S167 AC 4: it never holds the run's other work back).
					if (!scheduleDay || !settled())
					{
						log(`${day}: the schedule fetch or store failed (${reason}); left for the next run`);
						result.incomplete.push(day);
						continue;
					}
					log(`${day}: the schedule fetch or store failed (${reason}); its stored games keep no game type until a later run`);
				}
			}

			const asking = Object.fromEntries(EXTRA_SOURCES.map((source) => [source, !isSourceGivenUp(state.sources[source], day)])) as Record<ExtraSource, boolean>;
			const finals = scheduleDay.games.filter((game) => isFinalSummary(game) || fetchedFinals.has(game.gamePk));
			const windowMode = scheduleDay.windowMode;
			const remapDay = deps.remap === true && !remapped.has(day);
			const outcomes = await Promise.all(finals.map((game) => fetchGame(deps, game.gamePk, asking, now.toISOString(), windowMode, remapDay)));

			let repaired = 0;
			for (const [index, outcome] of outcomes.entries())
			{
				if (outcome.kind === "feedFailed")
				{
					complete = false;
					log(`${day}: game ${finals[index]!.gamePk}'s live feed failed (${outcome.reason}); left for the next run`);
				}
				if (outcome.kind === "repaired" || ((outcome.kind === "remapped" || outcome.kind === "feedFailed") && outcome.repaired === true)) repaired++;
				if (outcome.kind === "fetched" || outcome.kind === "remapped") askedMlb = true;
			}
			result.repaired += repaired;
			let stateChanged = false;

			// The give-up rule (AC 7): a day counts for a source only when it was asked for some game.
			for (const source of EXTRA_SOURCES)
			{
				const answers = outcomes.flatMap((outcome) => outcome.kind === "fetched" && outcome.answered[source] !== undefined ? [outcome.answered[source]] : []);
				if (answers.length === 0) continue;
				const before = state.sources[source] ?? {
					stretches: [],
				};
				const after = recordSourceDay(before, day, !answers.includes(true), range.to);
				if (after === before) continue;
				state.sources[source] = after;
				stateChanged = true;
				// Every counted day is newer than any give-up so far, so a new give-up moves the newest one.
				const givenUpAt = sourceGivenUpAt(after);
				if (givenUpAt !== undefined && givenUpAt !== sourceGivenUpAt(before))
				{
					result.givenUp[source] = givenUpAt;
					log(`${day}: gave up ${source} after ${GIVE_UP_AFTER_DAYS} days of games without it in a row; not asked again for older days`);
				}
			}
			// Saved before the day's games are written, so a stop between the two can't lose the day's answers.
			if (stateChanged) await deps.state.save(state);

			let stored = 0;
			let rewritten = 0;
			for (const outcome of outcomes)
			{
				if (outcome.kind === "fetched" && (await ingestGame(writes, outcome.game, outcome.feedTime)).changed) stored++;
				// S292: through the same version-guarded write, so a re-map that changes nothing writes nothing.
				if (outcome.kind === "remapped" && (await ingestGame(writes, outcome.game, outcome.feedTime)).changed) rewritten++;
			}
			stored += rewritten;
			result.gamesStored += stored;
			result.remapped += rewritten;
			// S292: kept once the day's re-mapped games are written, so a stop before then re-maps the day on resume; a day
			// whose stored game's feed failed is left for the next run.
			if (remapDay && !outcomes.some((outcome) => outcome.kind === "feedFailed" && outcome.remap))
			{
				remapped.add(day);
				if (++unsavedRemapped >= REMAP_SAVE_EVERY_DAYS) await saveRemapped();
			}
			// Judged once the day's games are written, since a feed's final can settle a game's state (S150).
			if (askedMlb)
			{
				held = await readJoinedScheduleDay(deps, day, now) ?? held;
				if (!settled()) complete = false;
			}

			if (!complete) result.incomplete.push(day);
			if (!askedMlb && complete && repaired === 0)
			{
				result.alreadyComplete++;
				continue;
			}
			const givenUp = Object.keys(result.givenUp);
			log(`${day}: ${finals.length} final, ${stored} stored${rewritten > 0 ? ` (${rewritten} re-mapped)` : ""}${repaired > 0 ? `, ${repaired} repaired` : ""}${complete ? "" : ", incomplete (checked again next run)"}${givenUp.length > 0 ? `; given up: ${givenUp.join(", ")}` : ""}`);
		}
	}
	catch (error)
	{
		// S292: a thrown error still keeps the days finished since the last save. A save that fails too is logged, so it
		// can't hide the error that stopped the run.
		try
		{
			await saveRemapped();
		}
		catch (saveError)
		{
			log(`the re-mapped days could not be saved (${failureReason(saveError)}); they are re-mapped again next run`);
		}
		throw error;
	}
	// S292: the days finished since the last save, at the end of the walk or a stop.
	await saveRemapped();
	return result;
}
