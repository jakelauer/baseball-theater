/**
 * S254 AC 5's one live check: one request to each host BT reads, through `withBtUserAgent`, so MLB and Savant are seen
 * answering BT's own identity (`BT_USER_AGENT`) before it ships. Each request is one BT's code really makes (the URL
 * builders and headers `HttpMlbStatsClient` and the recorder use), never a host's root, which can answer 403 or 404 to
 * anyone. Run by hand, never by tests or CI (`pnpm --filter functions exec tsx src/scripts/check-user-agent.ts`): it
 * prints one line per host, `<host> <path> answered <status>`, and writes nothing.
 *
 * A refusal (401, 403, 451) means stop and ask the owner (S254 AC 5): BT never changes its identity to get past one. A
 * request that fails before MLB answers (the network of the machine running this) is printed as unchecked, not as an
 * answer.
 */
import type { MlbRequest } from "../adapters/http/mlb.js";
import {
	graphContentRequest, playerOfTheGameUrl, playMetricsUrl, savantGameFeedUrl, searchHighlightsRequest, seasonsUrl,
} from "../adapters/http/mlb.js";
import { BT_USER_AGENT, withBtUserAgent } from "../adapters/http/user-agent.js";

/** A final game BT has recorded (2026-09-05, fixtures' 823823), so every game-keyed source has an answer to give. */
const GAME_PK = 823823;

/** One request per host BT reads, each as the client asks it. */
const REQUESTS: MlbRequest[] = [
	{
		url: seasonsUrl(2026),
	},
	{
		url: playerOfTheGameUrl(GAME_PK),
	},
	searchHighlightsRequest("walk-off"),
	graphContentRequest(GAME_PK),
	{
		url: playMetricsUrl(GAME_PK),
	},
	{
		url: savantGameFeedUrl(GAME_PK),
	},
];

const send = withBtUserAgent((input, init) => fetch(input, init));
console.log(`User-Agent: ${BT_USER_AGENT}`);
for (const { url, headers } of REQUESTS)
{
	const asked = new URL(url);
	try
	{
		const response = await send(url, {
			headers: {
				accept: "application/json",
				...headers,
			},
		});
		await response.body?.cancel();
		console.log(`${asked.hostname} ${asked.pathname} answered ${response.status}`);
	}
	catch (error)
	{
		console.log(`${asked.hostname} ${asked.pathname} unchecked: ${error instanceof Error ? error.message : String(error)}`);
	}
}
