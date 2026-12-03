/**
 * Who BT says it is to MLB (S254), and what it does when MLB says no.
 *
 * Every request BT's server and scripts make to MLB's hosts (the Stats API, mlb.com, MLB's search and GraphQL hosts,
 * the play-metrics host) and to Baseball Savant goes through {@link withBtUserAgent}: `HttpMlbStatsClient` builds its
 * fetch through it once, and the fixture recorder builds each of its two fetches through it. Hosts that are not MLB's
 * (the Chadwick register on GitHub, Cloudflare's purge API, the identity provider) are left alone. The rule, and where
 * the wrapper's instances are made, is written down in `docs/v3/SAVANT-DATA.md` § Terms of use.
 */

/**
 * BT's User-Agent on every MLB and Savant request, and on the Patreon members read (S298): the product's name and where MLB can read what BT is, in the usual
 * `Product (+URL)` form. A legal research note the owner read on 2026-11-28 advised that BT, reading pages and APIs
 * open to anyone, identify itself honestly and never get around a block; the owner, the same day:
 * "I want to do all your suggestions except redrawing the fields (which I'll do but not yet)."
 * One identity, set here only: nothing picks between identities, and the owner may change the words, which changes
 * only this constant.
 */
export const BT_USER_AGENT = "BaseballTheater (+https://baseball.theater/about)";

/**
 * The statuses that mean an MLB or Savant host refused BT (401 unauthorized, 403 forbidden, 451 unavailable for legal
 * reasons). They are answered as they are: never retried, never asked again with other headers, another host or
 * another path, and BT keeps its normal cadence (no back-off; whether to pause a refused host is the owner's call).
 */
export const REFUSAL_STATUSES: ReadonlySet<number> = new Set([401, 403, 451]);

/** The structured line logged the first time a host refuses BT, through one wrapper (Workers Logs indexes its fields). */
export type UpstreamRefusedLine = {
	event: "upstream-refused";
	host: string;
	status: number;
	/** The path asked, without its query. */
	path: string;
};

/** The URL a fetch asks, whichever form it was given in. */
function requestUrl(input: Parameters<typeof fetch>[0]): URL
{
	return new URL(input instanceof Request ? input.url : String(input));
}

/**
 * `fetchImpl` (the runtime's `fetch`, `PoliteFetch`'s, or a test's) with BT's identity on every request: the caller's
 * own headers kept as given, an object or a `Headers` (or a `Request`'s, when no `init` headers are given), and
 * `User-Agent` set to {@link BT_USER_AGENT} over any the caller set, so a request can't name another identity.
 *
 * A refusal ({@link REFUSAL_STATUSES}) is answered unchanged and logged as one {@link UpstreamRefusedLine}, here rather
 * than in each caller because some callers (`fetchVenueField`, `fetchContent`) swallow a non-OK answer. At most one
 * line per host for each wrapper instance, so a run that keeps asking a refused host logs it once; a new instance (a
 * new `HttpMlbStatsClient`, a new recorder call) logs it again.
 */
export function withBtUserAgent(fetchImpl: typeof fetch): typeof fetch
{
	const refusedHosts = new Set<string>();
	return async (input, init) =>
	{
		const headers = new Headers(init?.headers ?? (input instanceof Request ? input.headers : undefined));
		headers.set("User-Agent", BT_USER_AGENT);
		const response = await fetchImpl(input, {
			...init,
			headers,
		});
		if (REFUSAL_STATUSES.has(response.status))
		{
			const url = requestUrl(input);
			if (!refusedHosts.has(url.hostname))
			{
				refusedHosts.add(url.hostname);
				const line: UpstreamRefusedLine = {
					event: "upstream-refused",
					host: url.hostname,
					status: response.status,
					path: url.pathname,
				};
				console.warn(line);
			}
		}
		return response;
	};
}
