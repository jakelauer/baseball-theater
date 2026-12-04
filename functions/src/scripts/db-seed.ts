/**
 * `pnpm db:seed` (S51): migrates the local Postgres (compose.yaml) and ingests every committed
 * fixture day into it. It connects where the Worker's Hyperdrive binding does locally — the
 * `localConnectionString` in wrangler.jsonc — unless `BT_DATABASE_URL` says otherwise. Safe to
 * run on every `pnpm dev`: migrations already applied are skipped and seeding again changes
 * nothing. It refuses a non-local host, so it can't seed a hosted database by mistake. Then it
 * loads the dev seed file (S112) when there is one, or says which command makes it.
 */
import {
	FIXTURES_ROOT, FixtureMlbStatsClient, nodeFixtureFiles,
} from "../adapters/fixtures/mlb.js";
import { openPostgres } from "../adapters/postgres/connect.js";
import {
	databaseTarget, isLocalDbHost, localConnectionString,
} from "../adapters/postgres/local.js";
import { migratePostgres } from "../adapters/postgres/migrate.js";
import {
	PostgresGameProjectionRepository, PostgresGameStateRepository, PostgresGameRepository, PostgresPitchTypeResultsRepository, PostgresPlayerFactsRepository,
	PostgresPlayerPercentileRepository, PostgresScheduleRepository,
} from "../adapters/postgres/repos.js";
import {
	DEFAULT_SEED_PATH, loadDevSeed, readDevSeed,
} from "../services/dev-seed.js";
import {
	seedFromFixtures, seedPitchTypeResults, seedPlayerFacts, seedPlayerPercentiles,
} from "../services/seed.js";

const url = process.env.BT_DATABASE_URL ?? localConnectionString();
// The host pg really connects to (a `?host=` parameter overrides the URL's); a `hostaddr` is refused outright.
const { host, hostaddr } = databaseTarget(url);
if (hostaddr !== undefined || !isLocalDbHost(host))
{
	console.error(hostaddr !== undefined
		? `[db:seed] refusing to seed ${host}: the connection string carries hostaddr=${hostaddr}, which pg ignores but psql and pg_dump connect to; name one host`
		: `[db:seed] refusing to seed ${host}: db:seed is for the local database only`);
	process.exit(2);
}

const { db, close } = await openPostgres(url);
try
{
	await migratePostgres(db);
	const deps = {
		mlb: new FixtureMlbStatsClient(),
		schedules: new PostgresScheduleRepository(db),
		games: new PostgresGameRepository(db),
		projections: new PostgresGameProjectionRepository(db),
		gameStates: new PostgresGameStateRepository(db),
		// S233 AC 9: every seeded final game's player facts, and a finished sweep pass, so local dev has facts.
		playerFacts: new PostgresPlayerFactsRepository(db),
		// S230 AC 7: the results-by-pitch-type daily pass over the seeded season, so local dev has before-game rows.
		pitchTypes: new PostgresPitchTypeResultsRepository(db),
		// S237 AC 7: the seeded season ranked directly (no cron runs under wrangler dev), so local dev has percentiles.
		percentiles: new PostgresPlayerPercentileRepository(db),
	};
	const days = await seedFromFixtures(deps, nodeFixtureFiles(FIXTURES_ROOT));
	console.log(`[db:seed] ${host}: migrated; seeded ${days.join(", ")}`);

	const seedFile = process.env.BT_DEV_SEED ?? DEFAULT_SEED_PATH;
	const seed = await readDevSeed(seedFile);
	if (seed)
	{
		console.log(`[db:seed] loading the dev seed (${seed.start} through ${seed.end}, ${seed.games.length} games, recorded ${seed.recordedAt})…`);
		const loaded = await loadDevSeed(deps, seed);
		console.log(`[db:seed] dev seed loaded: ${loaded} days`);
		// S233 AC 9: the dev seed's own days, which `seedFromFixtures` (it extracts the fixture days) never sees; a second
		// finished pass is harmless (the gate needs at least one).
		const now = new Date();
		await seedPlayerFacts(deps, seed.days.map((day) => day.date), now);
		// S230 AC 7: and the pitch-type pass over every seeded day, fixtures and dev seed alike, now that both are extracted.
		await seedPitchTypeResults(deps, [...days, ...seed.days.map((day) => day.date)], now);
		// S237 AC 7: and the ranking over every seeded day's season, now that the dev seed's games are extracted too.
		await seedPlayerPercentiles(deps, [...days, ...seed.days.map((day) => day.date)], now);
	}
	else
	{
		console.log(`[db:seed] no dev seed at ${seedFile}; for the end of last season and the postseason, run: pnpm seed:refresh`);
	}
}
finally
{
	await close();
}
