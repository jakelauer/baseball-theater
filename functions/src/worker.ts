/**
 * The API as a Cloudflare Worker (S45; ADR-017). `fetch` serves `/api/*` through the
 * same Fetch-standard `handleApiRequest` the Node server adapts; everything else is
 * the web app, served from `web/dist` by the assets binding before the Worker runs
 * (`wrangler.jsonc`). `scheduled` is the per-minute cron trigger: it ensures one
 * `game-ingest:<gamePk>` Durable Object per in-window game (S48; ADR-020), whose alarms
 * own the ADR-002 cadence, refreshes at most one due schedule month of the fill window
 * (S194, `refreshDueScheduleMonth`), so every month is checked against MLB about every six
 * hours with no second cron expression, and re-checks at most one recently finished game's full
 * detail (S212, `recheckDueGame`), syncs at most one Chadwick register file into the players' outside ids
 * (S209, `syncPlayerRegister`), runs one tick of the extras repair pass (S260, `repairStoredExtras`: at most one stored
 * game asked for the extras it is missing), extracts at most five due final games' player facts (S233,
 * `extractDuePlayerFacts`), and keeps BT's results by pitch type from them (S230, `runPitchTypeResults`: two statements
 * a tick, a third only when its daily pass or today step is due) and BT's own percentile rankings (S237,
 * `runPlayerPercentiles`: two statements a tick, a third only when a ranking is due), and runs the Patreon members snapshot
 * (S298, `runPatreonSnapshot`: one age-out statement a tick, and only while the creator's token is set and the snapshot
 * isn't complete, at most two pages read), and sends the owner the AI failure report of each completed UTC day not yet sent
 * (S176, `sendAiFailureReports`: one statement a tick when there is none). Composition lives in `worker-app.ts`.
 */
import { DeferredWorkQueue, withDeferredWork } from "./adapters/background-work.js";
import { sendAiFailureReports } from "./services/ai-reports.js";
import { inDatabaseScope } from "./adapters/postgres/connect.js";
import { ensureGameIngest } from "./game-ingest-object.js";
import { handleApiRequest } from "./handlers/api.js";
import { ensureIngestRunning } from "./services/game-ingest.js";
import { retryOwedEdgePurges } from "./services/edge-purge.js";
import { repairStoredExtras } from "./services/extras-repair.js";
import { recheckDueGame } from "./services/game-recheck.js";
import { runPitchTypeResults } from "./services/pitch-type-results.js";
import { runPatreonSnapshot } from "./services/patreon-snapshot.js";
import { extractDuePlayerFacts } from "./services/player-facts.js";
import { runPlayerPercentiles } from "./services/player-percentiles.js";
import { syncPlayerRegister } from "./services/player-ids.js";
import { refreshDueScheduleMonth } from "./services/schedule-refresh.js";
import { tickAllowed, workerApp } from "./worker-app.js";
import type { WorkerEnv } from "./worker-app.js";

export { GameHubObject } from "./game-hub-object.js";
export { DayHubObject } from "./day-hub-object.js";
export { GameIngestObject } from "./game-ingest-object.js";

/** The part of the Workers `ExecutionContext` this Worker uses. */
type WorkerContext = { waitUntil(promise: Promise<unknown>): void };

export default {
	/**
	 * Each request on its own Postgres connection through Hyperdrive (S51), closed after the response. S216 AC 3: the
	 * request's deferred writes (`ScopedBackgroundWork`, the app's `BackgroundWork`) gather in its own queue and run after
	 * the response, inside the same `inDatabaseScope`, before the connection closes, all in `ctx.waitUntil`.
	 */
	async fetch(request: Request, env: WorkerEnv, ctx: WorkerContext): Promise<Response>
	{
		const app = workerApp(env);
		const deferred = new DeferredWorkQueue();
		const handle = () => withDeferredWork(deferred, () => handleApiRequest(request, app.context));
		return inDatabaseScope(env.HYPERDRIVE, handle, (closing) => ctx.waitUntil(closing), () => deferred.drain());
	},

	/**
	 * Each tick, in local dev only with `BT_INGEST_TICK=1` (`tickAllowed`): ensures an ingest
	 * object (`ensureRunning`) for each in-window game where the `GAME_INGEST` binding exists, and
	 * refreshes at most one due schedule month (S194, `refreshDueScheduleMonth`), which needs no
	 * binding but the database, and re-checks at most one due recently finished game (S212,
	 * `recheckDueGame`), whose writes purge the edge copy of what they change, and retries the purges a failure left owed
	 * (S212 review, `retryOwedEdgePurges`; one database read a tick, and only with purge credentials), and runs the
	 * player-id job (S209, `syncPlayerRegister`: at most one register file a tick, a conditional request on its stored
	 * ETag, none when no file is due; live MLB data only), and the extras repair pass (S260, `repairStoredExtras`: at most
	 * one game's 4 MLB requests a tick, a marked game first, 2 statements a tick once its walk has ended), and the player-facts
	 * step (S233, `extractDuePlayerFacts`: one statement when nothing is due), and the pitch-type-results step (S230,
	 * `runPitchTypeResults`: two statements when nothing is due), and the ranking step (S237, `runPlayerPercentiles`: two
	 * statements when nothing is due), and the Patreon members snapshot (S298, `runPatreonSnapshot`: one statement when the creator's
	 * token isn't set, two (the age-out and the progress read) when it is and the read is complete or can't run), and the AI failure
	 * report (S176 AC 6, `sendAiFailureReports`: one statement when no day is owed). Each runs in its own
	 * `waitUntil` and its own database scope, so one that rejects (and is logged by the runtime)
	 * doesn't stop the others. A preview's
	 * `crons: []` (`wrangler.jsonc`) means previews never run either.
	 *
	 * S220: each job's scope logs one line of its database round trips (kind `cron`, `job` naming it),
	 * one line per job rather than per tick, because Smart Placement alone doesn't move the cron near Neon
	 * and every query may pay the distance. Staging's `placement.hint` (with mode "smart", a hint that seeds
	 * Smart Placement, not a pin) is expected to move it there; these lines will show whether it does. The ingest objects it
	 * ensures are created with `BT_INGEST_LOCATION_HINT` (`gameIngestStub`).
	 */
	async scheduled(_controller: unknown, env: WorkerEnv, ctx: WorkerContext): Promise<void>
	{
		if (!tickAllowed(env)) return;
		const app = workerApp(env);
		const namespace = env.GAME_INGEST;
		if (namespace)
		{
			const ensure = (gamePk: number) => ensureGameIngest(namespace, gamePk, env.BT_INGEST_LOCATION_HINT);
			ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => ensureIngestRunning(app.ingest, ensure), undefined, undefined, {
				kind: "cron",
				job: "ingest-start",
			}));
		}
		ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => refreshDueScheduleMonth(app.ingest), undefined, undefined, {
			kind: "cron",
			job: "month-refresh",
		}));
		ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => recheckDueGame(app.ingest), undefined, undefined, {
			kind: "cron",
			job: "game-recheck",
		}));
		ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => retryOwedEdgePurges(app.ingest), undefined, undefined, {
			kind: "cron",
			job: "edge-purge-retry",
		}));
		// S260 AC 4: one tick of the extras repair pass (at most one game asked: a marked one first, else the walk's next).
		ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => repairStoredExtras(app.ingest), undefined, undefined, {
			kind: "cron",
			job: "extras-repair",
		}));
		// S233 AC 5: the player-facts step, in a scope of its own: one due-and-claim statement, then at most
		// PLAYER_FACTS_GAMES_PER_RUN games read and extracted (none when nothing is due).
		const { playerFacts } = app.ingest;
		if (playerFacts)
		{
			ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => extractDuePlayerFacts({
				playerFacts,
				games: app.ingest.games,
			}), undefined, undefined, {
				kind: "cron",
				job: "player-facts",
			}));
		}
		// S230 AC 4: the pitch-type-results step, in a scope of its own: the check and the gate (two statements), and, only
		// when due, one write (the daily pass or the today step).
		const { pitchTypes } = app.ingest;
		if (playerFacts && pitchTypes)
		{
			ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => runPitchTypeResults({
				pitchTypes,
				playerFacts,
			}), undefined, undefined, {
				kind: "cron",
				job: "pitch-type-results",
			}));
		}
		// S237 AC 3: the ranking step, in a scope of its own: the check and the gate (two statements), and, only when the
		// facts changed and a day has passed, the one ranking statement.
		const { percentiles } = app.ingest;
		if (playerFacts && percentiles)
		{
			ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => runPlayerPercentiles({
				percentiles,
				playerFacts,
			}), undefined, undefined, {
				kind: "cron",
				job: "player-percentiles",
			}));
		}
		// S298 AC 5–6: the Patreon members snapshot, in a scope of its own: the age-out's one delete, and, only while the
		// creator's token and campaign id are set and no completed snapshot is stored, at most two pages read and written.
		ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => runPatreonSnapshot(app.patreon), undefined, undefined, {
			kind: "cron",
			job: "patreon-snapshot",
		}));
		// S176 AC 6: the owner's daily AI failure report, in a scope of its own: one read of the days owed, and only for each
		// such day its items, its email and its flag.
		ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => sendAiFailureReports(app.ai), undefined, undefined, {
			kind: "cron",
			job: "ai-failure-reports",
		}));
		// S209 AC 3: one register file's sync, in a scope of its own so its database waits show in their own round-trip line.
		const {
			playerIds, playerRegister, playerXrefs,
		} = app.ingest;
		if (playerIds && playerRegister && playerXrefs)
		{
			ctx.waitUntil(inDatabaseScope(env.HYPERDRIVE, () => syncPlayerRegister({
				playerIds,
				register: playerRegister,
				xrefs: playerXrefs,
			}), undefined, undefined, {
				kind: "cron",
				job: "player-ids",
			}));
		}
	},
};
