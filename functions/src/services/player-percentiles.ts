/**
 * The cron's ranking step and the percentiles route's answer (S237 AC 3, AC 6): BT ranks qualified players itself from
 * S233's facts (owner, 2026-11-28: "Compute our own (Recommended)"), at most once a day and only when the facts changed,
 * under the owner's cost rule ("For the computation ones though, I want to focus on performance of the computation. I
 * don't want to end up spending a ton on compute"). Each run is the check and S233's batch gate (two statements), and,
 * only when due, the ranking: one statement (`PlayerPercentileRepository.rank`) that reads the season's facts once.
 */
import type { PlayerPercentilesResponse } from "@bt/domain/api-routes";
import { percentileMetric } from "@bt/domain/percentiles";
import { mlbToday } from "@bt/domain/scoreboard-date";
import { servedSeason } from "@bt/domain/served-season";
import type {
	PlayerFactsRepository, PlayerPercentileRankResult, PlayerPercentileRepository,
} from "@bt/ports";
import { factsBatchDue } from "./player-facts.js";

/**
 * The most rows the check (statement 1) reads (S237 AC 5): the newest season's index probe on `player_game_facts` (at
 * most 2 rows) and the state rows of `mlbToday`'s year and the year before by key (2), the two seasons `servedSeason`
 * can answer.
 */
export const PERCENTILE_CHECK_MAX_ROWS_READ = 2 + 2;

/** The statements a ranking run makes (S237 AC 5): the check, the gate, then the ranking; an idle run makes the first two. */
export const PERCENTILE_RANK_STATEMENTS_PER_RUN = 3;

/** What the ranking statement's rows read are held against (S237 AC 5), counted from the season it ranks. */
export type PercentileRankRows = {
	/** The ranked season's `player_game_facts` rows. */
	factRows: number;
	/** Its state records in `player_facts_games`, which the team games are counted from. */
	stateRecords: number;
	/** The season's stored `player_percentiles` rows the ranking replaces. */
	storedPercentiles: number;
};

/** The most rows the ranking statement reads (S237 AC 5): 1.5 × one pass over each of what it reads. */
export const PERCENTILE_RANK_MAX_ROWS_READ = (rows: PercentileRankRows): number => 1.5 * (rows.factRows + rows.stateRecords + rows.storedPercentiles);

export type PlayerPercentileDeps = {
	percentiles: PlayerPercentileRepository;
	/** S233's facts, for the batch gate (`factsBatchDue`). */
	playerFacts: Pick<PlayerFactsRepository, "gateReading">;
	now?: () => Date;
};

/** What one run did: the season it served, whether it ranked, its statements and the ranking's result. */
export type PlayerPercentileRunResult = {
	season: number;
	ranked: boolean;
	statements: number;
	result?: PlayerPercentileRankResult;
};

/**
 * One run of the ranking step (S237 AC 3): the check (the newest season with facts and the candidate seasons' state rows),
 * then S233's gate (`factsBatchDue`) for the season `servedSeason` answers, given that season's state row; and, only
 * when the gate answers due (facts changed since the watermark, at most once a day, the sweep's pass at the current
 * extractor version finished, no game of the season claimed inside its lease), the ranking at the gate's watermark. A
 * season with no state row (the season's turn) ranks at once; an earlier season keeps its last ranking.
 */
export async function runPlayerPercentiles(deps: PlayerPercentileDeps): Promise<PlayerPercentileRunResult>
{
	const now = deps.now?.() ?? new Date();
	const today = mlbToday(now);
	const reading = await deps.percentiles.check(Number(today.slice(0, 4)));
	const season = servedSeason(today, reading.newestFactsSeason === null ? [] : [reading.newestFactsSeason]);
	const state = reading.states.find((row) => row.season === season) ?? null;
	const gate = await factsBatchDue(deps.playerFacts, season, state && {
		watermark: state.watermark,
		ranAt: state.rankedAt,
	}, now);
	if (!gate.due || gate.watermark === null)
	{
		return {
			season,
			ranked: false,
			statements: PERCENTILE_RANK_STATEMENTS_PER_RUN - 1,
		};
	}
	const result = await deps.percentiles.rank({
		season,
		watermark: gate.watermark,
		at: now.toISOString(),
		read: state,
	});
	return {
		season,
		ranked: true,
		statements: PERCENTILE_RANK_STATEMENTS_PER_RUN,
		result,
	};
}

/**
 * The percentiles route's answer (S237 AC 6): the season `servedSeason` gives over the newest ranked season (so the
 * route moves to a new season only once its first ranking is written), and the asked players' rows for it, each with
 * its metric's label, side and pool rule from `PERCENTILE_METRICS`; a player with none is left out. It reads only
 * `player_percentiles` and never ranks.
 */
export async function readPlayerPercentiles(repo: PlayerPercentileRepository, personIds: readonly number[], now: Date): Promise<PlayerPercentilesResponse>
{
	const newest = await repo.newestSeason();
	const season = servedSeason(mlbToday(now), newest === null ? [] : [newest]);
	const rows = await repo.percentilesOf(season, personIds);
	const players = new Map<number, PlayerPercentilesResponse["players"][number]>();
	for (const row of rows)
	{
		const metric = percentileMetric(row.metric);
		// A row of a metric the table no longer holds (one removed since it was ranked) is not served; the next ranking deletes it.
		if (metric === undefined) continue;
		const player = players.get(row.personId) ?? {
			personId: row.personId,
			percentiles: [],
		};
		players.set(row.personId, player);
		player.percentiles.push({
			metric: metric.id,
			label: metric.label,
			side: metric.side,
			pool: metric.pool.rule,
			value: row.value,
			percentile: row.percentile,
			source: "bt",
		});
	}
	return {
		source: "bt",
		season,
		players: [...players.values()].sort((a, b) => a.personId - b.personId),
	};
}
