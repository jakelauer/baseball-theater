/**
 * BT's own results by pitch type (S230 AC 1, AC 6): per game, each player's counts with each pitch type, in each role,
 * so a season's results are sums of stored rows, never a read of every game document, and the rates served from them.
 * The owner chose to compute them rather than download Savant's pitch-arsenal file (2026-11-28, asked whether S230
 * should download that leaderboard or compute the figures from the pitches BT stores: "If we can compute it without
 * exorbitant cost, do that"). Every count goes through S233's shared play predicates, so a swing, a strikeout or a
 * hard-hit ball means here what it means in the player facts and the live batter line.
 */
import {
	isSwing, isSwingingStrike, pitchOutcome,
} from "./pitch-outcome.js";
import {
	isAtBat, isBattedBall, isHardHit, isHit, isPlateAppearance, isStrikeout, isWalk, totalBases,
} from "./play-predicates.js";
import type { PlayerFactsRole } from "./player-facts.js";
import type {
	AtBat, AutomaticCall, PitchEvent,
} from "./plays.js";
import type { GameSnapshot } from "./types.js";

/**
 * The pitch type a count is filed under when no pitch type applies (BT's rule): a plate appearance's result that no
 * pitch decided (a strikeout on an automatic strike after the last pitch, a walk with no pitch), and a pitch MLB sent
 * no type for. A named sentinel because the type is part of each row's key. It is never an answer's kind
 * (`PitchTypeAnswerKind`'s `unavailable` is a different thing).
 */
export const PITCH_TYPE_NONE = "none";

/**
 * The pitch types that are not a pitcher's choice of pitch (BT's rule): {@link PITCH_TYPE_NONE}, MLB's intentional ball
 * (`IN`) and pitchout (`PO`). A type's usage leaves them out of its denominator, and their own usage is null.
 */
export const NOT_PITCH_CHOICES: ReadonlySet<string> = new Set([PITCH_TYPE_NONE, "IN", "PO"]);

/**
 * One player's counts with one pitch type in one role (S230 AC 1). Per pitch: every pitch of the type, swings, whiffs,
 * batted balls, hard-hit batted balls, two-strike pitches, and put-aways (a two-strike pitch the plate appearance's
 * strikeout is credited to). Per plate appearance, filed under the type that decided it
 * ({@link playerGamePitchTypeFacts}): plate appearances, at-bats, hits, total bases, strikeouts and walks.
 */
export type PitchTypeCounts = {
	pitches: number;
	swings: number;
	whiffs: number;
	battedBalls: number;
	hardHitBalls: number;
	twoStrikePitches: number;
	putAways: number;
	plateAppearances: number;
	atBats: number;
	hits: number;
	totalBases: number;
	strikeouts: number;
	walks: number;
};

/**
 * {@link PitchTypeCounts}' fields in one fixed order (S230 AC 3): the Postgres columns, the per-game totals blob's
 * entries (an array of counts in this order) and the in-memory double all follow it, so the stored shape can't drift.
 */
export const PITCH_TYPE_COUNT_FIELDS: readonly (keyof PitchTypeCounts)[] = [
	"pitches", "swings", "whiffs", "battedBalls", "hardHitBalls", "twoStrikePitches", "putAways",
	"plateAppearances", "atBats", "hits", "totalBases", "strikeouts", "walks",
];

/**
 * The most calendar dates one run of the daily pass rewrites (S230 AC 3, the database review: a whole season's first
 * pass "cannot finish inside Hyperdrive's 60 s statement limit"). A longer span goes on from a resume date at the next
 * runs, one a minute, so a span of N dates costs ⌈N / 30⌉ reads of the season's facts. Measured on PGlite at 2,430 games,
 * a 30-date run of a full season takes about 9 s (`docs/v3/SAVANT-DATA.md`).
 */
export const PITCH_TYPE_PASS_MAX_DATES = 30;

/**
 * The most pitch-type fact rows of seasons before the year before that one daily run deletes (S230 AC 4): a season's
 * 390,000 rows go over about eight runs, so the delete never grows with a season. Measured with a 30-date run of a full
 * season, a batch adds about 0.5 s on PGlite.
 */
export const PITCH_TYPE_RETENTION_MAX_ROWS = 50_000;

/** One row of a game's results by pitch type: a player, a role, a pitch type (MLB's `details.type` code, or {@link PITCH_TYPE_NONE}) and its counts. */
export type PlayerGamePitchTypeFacts = PitchTypeCounts & {
	playerId: number;
	role: PlayerFactsRole;
	pitchType: string;
};

/** Counts at zero. */
export function emptyPitchTypeCounts(): PitchTypeCounts
{
	return {
		pitches: 0,
		swings: 0,
		whiffs: 0,
		battedBalls: 0,
		hardHitBalls: 0,
		twoStrikePitches: 0,
		putAways: 0,
		plateAppearances: 0,
		atBats: 0,
		hits: 0,
		totalBases: 0,
		strikeouts: 0,
		walks: 0,
	};
}

/** A pitch's type as a row's key: MLB's code, or {@link PITCH_TYPE_NONE} when it sent none (null or empty). */
function pitchTypeOf(pitch: PitchEvent): string
{
	return pitch.details.type || PITCH_TYPE_NONE;
}

/**
 * The count after a pitch or an automatic call, from the count before it and its call (S230 AC 1; S292), or null when
 * the call doesn't say: an automatic ball adds a ball and an automatic strike a strike (S292); for a pitch, a ball (a
 * hit-by-pitch among them) adds a ball; a called strike (`C`) and every swinging strike ({@link isSwingingStrike}: foul
 * tips and missed bunts too) add a strike; a foul bunt (`L`) adds a strike at any count; any other foul adds one below
 * two strikes; a ball in play changes nothing. A strike with any other call is not read.
 */
function countAfter(before: { balls: number;
	strikes: number; }, event: PitchEvent | AutomaticCall): { balls: number;
		strikes: number; } | null
{
	if ("kind" in event) return event.kind === "ball" ? {
		balls: before.balls + 1,
		strikes: before.strikes,
	} : {
		balls: before.balls,
		strikes: before.strikes + 1,
	};
	const pitch = event;
	const outcome = pitchOutcome(pitch);
	if (outcome === "inPlay") return before;
	if (outcome === "ball") return {
		balls: before.balls + 1,
		strikes: before.strikes,
	};
	const call = pitch.details.call ?? "";
	const foul = isSwing(pitch) && !isSwingingStrike(pitch);
	if (call === "C" || call === "L" || isSwingingStrike(pitch) || (foul && before.strikes < 2)) return {
		balls: before.balls,
		strikes: before.strikes + 1,
	};
	if (foul) return before;
	return null;
}

/**
 * Whether each pitch of a plate appearance was thrown with two strikes, at the count in force when it was thrown (S230
 * AC 1; S292, owner, 2026-12-01: "All pitches should be counted as thrown at the count that is actually active at the
 * time in the game."). The at-bat's pitches and automatic calls ({@link AutomaticCall}) are walked together in MLB's
 * order from 0–0, each call placed before the pitch its `pitchesBefore` names. MLB's `count` on an event is the count
 * after it, so the count before an event is the previous event's, pitch or automatic call. It holds only when that count
 * and the event's call give the event's own reported count ({@link countAfter}); when they don't, the count before it
 * is unknown and, for a pitch, the pitch is no two-strike pitch. A disagreeing pitch voids only itself: its reported
 * count is the next event's count before, as S230 reads a pitch after a pitch (so an at-bat of pitches alone counts as
 * S230 counted it). A disagreeing automatic call voids the next event too (S292 AC 2: "a reported count that disagrees
 * still leaves the next count unknown"), and an unknown count carries through calls until a pitch reports one again.
 * An at-bat stored without its automatic calls (before S292, until the backfill's re-map reaches it) is counted from its
 * pitches alone, exactly as S230 counted it.
 */
function twoStrikePitches(play: Pick<AtBat, "pitches" | "automaticCalls">): boolean[]
{
	const calls = [...play.automaticCalls ?? []].sort((a, b) => a.index - b.index);
	let before = {
		balls: 0,
		strikes: 0,
	};
	// Whether `before` can be trusted: false only after an automatic call that was itself unknown.
	let beforeKnown = true;
	const step = (event: PitchEvent | AutomaticCall) =>
	{
		const after = countAfter(before, event);
		const known = beforeKnown && after !== null && after.balls === event.count.balls && after.strikes === event.count.strikes;
		const twoStrikes = known && before.strikes === 2;
		before = {
			balls: event.count.balls,
			strikes: event.count.strikes,
		};
		beforeKnown = "kind" in event ? known : true;
		return twoStrikes;
	};
	let next = 0;
	return play.pitches.map((pitch, index) =>
	{
		for (; next < calls.length && calls[next]!.pitchesBefore <= index; next++) step(calls[next]!);
		return step(pitch);
	});
}

/**
 * The pitch that decided a plate appearance's result, or null (S230 AC 1): its last pitch, when it was put in play or
 * hit the batter (`H`), or its count after it agrees with the event (three strikes for a strikeout, four balls for a
 * walk). Otherwise no pitch decided it: a strikeout on an automatic strike after the last pitch, a walk with no pitch,
 * catcher's interference. This follows Savant's convention of crediting a result to its last pitch (the agent's
 * reading of it).
 */
function decidingPitch(play: Pick<AtBat, "result" | "pitches">): PitchEvent | null
{
	const last = play.pitches.at(-1);
	if (last === undefined) return null;
	if (last.details.isInPlay || last.details.call === "H") return last;
	if (isStrikeout(play) && last.count.strikes === 3) return last;
	if (isWalk(play) && last.count.balls === 4) return last;
	return null;
}

/**
 * Every player's results by pitch type from one game (S230 AC 1): a row per player, role (batter, pitcher) and pitch
 * type (MLB's `details.type`, the code a live pitch carries; {@link PITCH_TYPE_NONE} when it has none), batters first,
 * each in order of first appearance. Each pitch counts on both sides, as in `playerGameFacts`: the batter's rows hold
 * what they saw, the pitcher's what they threw, so for every player and role the sums over pitch types equal
 * `playerGameFacts`' pitches, swings, whiffs, plate appearances, strikeouts, walks, batted balls and hard-hit balls.
 *
 * A plate appearance's result (S233's {@link isPlateAppearance}: plate appearance, at-bat, hit, total bases,
 * strikeout, walk) is credited to the type of the pitch that decided it ({@link decidingPitch}), else to
 * {@link PITCH_TYPE_NONE}. A put-away is a two-strike pitch ({@link twoStrikePitches}) that strikeout is credited to, so
 * a strikeout on an automatic strike after a two-strike pitch is no put-away for that pitch.
 */
export function playerGamePitchTypeFacts(snapshot: Pick<GameSnapshot, "plays">): PlayerGamePitchTypeFacts[]
{
	const rows = new Map<string, PlayerGamePitchTypeFacts>();
	const row = (playerId: number, role: PlayerFactsRole, pitchType: string) =>
	{
		const key = `${role}:${playerId}:${pitchType}`;
		let found = rows.get(key);
		if (found === undefined)
		{
			found = {
				playerId,
				role,
				pitchType,
				...emptyPitchTypeCounts(),
			};
			rows.set(key, found);
		}
		return found;
	};
	for (const play of snapshot.plays)
	{
		const players: [number, PlayerFactsRole][] = [[play.matchup.batter.id, "batter"], [play.matchup.pitcher.id, "pitcher"]];
		const twoStrikes = twoStrikePitches(play);
		const decider = isPlateAppearance(play) ? decidingPitch(play) : null;
		play.pitches.forEach((pitch, index) =>
		{
			for (const [playerId, role] of players)
			{
				const counts = row(playerId, role, pitchTypeOf(pitch));
				counts.pitches++;
				if (isSwing(pitch)) counts.swings++;
				if (isSwingingStrike(pitch)) counts.whiffs++;
				if (isBattedBall(pitch)) counts.battedBalls++;
				if (isHardHit(pitch)) counts.hardHitBalls++;
				if (twoStrikes[index]) counts.twoStrikePitches++;
				if (twoStrikes[index] && pitch === decider && isStrikeout(play)) counts.putAways++;
			}
		});
		if (!isPlateAppearance(play)) continue;
		const pitchType = decider === null ? PITCH_TYPE_NONE : pitchTypeOf(decider);
		for (const [playerId, role] of players)
		{
			const counts = row(playerId, role, pitchType);
			counts.plateAppearances++;
			if (isAtBat(play)) counts.atBats++;
			if (isHit(play)) counts.hits++;
			counts.totalBases += totalBases(play);
			if (isStrikeout(play)) counts.strikeouts++;
			if (isWalk(play)) counts.walks++;
		}
	}
	return [...rows.values()].sort((a, b) => (a.role === b.role ? 0 : a.role === "batter" ? -1 : 1));
}

/**
 * The rates served beside a pitch type's counts (S230 AC 6), each a fraction (0 to 1; a view multiplies a percentage
 * by 100), null when its denominator is 0: usage (the type's pitches over the player's pitches in that role with a type
 * that is a pitch choice, `none`, intentional balls `IN` and pitchouts `PO` left out; null for those types themselves), batting average (hits
 * over at-bats), slugging (total bases over at-bats), whiff rate (whiffs over swings), strikeout rate (strikeouts over
 * plate appearances), put-away rate (put-aways over two-strike pitches) and hard-hit rate (hard-hit over batted balls).
 */
export type PitchTypeRates = {
	usage: number | null;
	battingAverage: number | null;
	slugging: number | null;
	whiffRate: number | null;
	strikeoutRate: number | null;
	putAwayRate: number | null;
	hardHitRate: number | null;
};

/** `part / whole`, or null when `whole` is 0. */
function rate(part: number, whole: number): number | null
{
	return whole === 0 ? null : part / whole;
}

/**
 * The rates of one player's entries in one role (S230 AC 6; ADR-025: the one implementation, which the pitch-types
 * route calls and S232's views will format), in the order given. Usage needs the role's other entries, so the whole
 * role is passed at once: its denominator is every entry's pitches whose type is a pitch choice.
 */
export function pitchTypeRates(entries: readonly (PitchTypeCounts & { pitchType: string })[]): PitchTypeRates[]
{
	const chosen = entries.filter((entry) => !NOT_PITCH_CHOICES.has(entry.pitchType)).reduce((sum, entry) => sum + entry.pitches, 0);
	return entries.map((entry) => ({
		usage: NOT_PITCH_CHOICES.has(entry.pitchType) ? null : rate(entry.pitches, chosen),
		battingAverage: rate(entry.hits, entry.atBats),
		slugging: rate(entry.totalBases, entry.atBats),
		whiffRate: rate(entry.whiffs, entry.swings),
		strikeoutRate: rate(entry.strikeouts, entry.plateAppearances),
		putAwayRate: rate(entry.putAways, entry.twoStrikePitches),
		hardHitRate: rate(entry.hardHitBalls, entry.battedBalls),
	}));
}
