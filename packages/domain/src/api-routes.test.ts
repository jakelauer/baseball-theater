import {
	describe, expect, it,
} from "vitest";
import {
	ApiRequestBodies, ApiRoutes, toMeResponse, type ApiResponseFor, type GameSnapshotResponse, type ScheduleDayResponse,
} from "./api-routes.js";
import { entitlementsForTier } from "./entitlements.js";
import type { GameSnapshot, ScheduleDay } from "./types.js";

describe("ApiRoutes", () =>
{
	it("is a runtime-enumerable table covering the schedule, schedule month, schedule month versions (S194), game, a game's results by pitch type (S230 AC 6), venue field drawing (S105), digest, highlight search, standings, scoreboard default-date, account, tier override (S215), sign-in, releases, player profiles (S209), player percentiles (S237 AC 6), clip views (S174) and the AI log's admin (S176 AC 8) routes", () =>
	{
		expect(Object.keys(ApiRoutes)).toEqual([
			"GET /api/v1/schedule",
			"GET /api/v1/schedule/month/:month",
			"GET /api/v1/schedule/month-versions/:year",
			"GET /api/v1/games/:gamePk",
			"GET /api/v1/games/:gamePk/pitch-types",
			"GET /api/v1/venues/:venueId/field.svg",
			"GET /api/v1/digest",
			"GET /api/v1/search/highlights",
			"GET /api/v1/standings",
			"GET /api/v1/scoreboard/default-date",
			"GET /api/v1/me",
			"POST /api/v1/me/download",
			"GET /api/v1/me/download",
			"GET /api/v1/me/download/:downloadId",
			"POST /api/v1/me/delete",
			"GET /api/v1/me/settings",
			"PUT /api/v1/me/settings",
			"GET /api/v1/me/tier-override",
			"PUT /api/v1/me/tier-override",
			"GET /api/v1/sign-in",
			"POST /api/v1/sign-in",
			"GET /api/v1/releases",
			"GET /api/v1/players/profiles",
			"GET /api/v1/players/percentiles",
			"POST /api/v1/clips/:mediaId/views",
			"GET /api/v1/admin/ai-outputs",
			"PUT /api/v1/admin/ai-outputs/:outputId/correction",
		]);
		// S174: a clip view answers 204 with no body.
		expect(ApiRoutes["POST /api/v1/clips/:mediaId/views"]).toBe("NoContentResponse");
		expect(ApiRoutes["GET /api/v1/admin/ai-outputs"]).toBe("AiOutputsResponse");
		expect(ApiRequestBodies["PUT /api/v1/admin/ai-outputs/:outputId/correction"]).toBe("AiCorrectionRequest");
		expect(ApiRoutes["GET /api/v1/players/profiles"]).toBe("PlayerProfilesResponse");
		expect(ApiRoutes["GET /api/v1/players/percentiles"]).toBe("PlayerPercentilesResponse");
		expect(ApiRoutes["GET /api/v1/games/:gamePk/pitch-types"]).toBe("GamePitchTypesResponse");
		expect(ApiRoutes["GET /api/v1/releases"]).toBe("ReleasesResponse");
		expect(ApiRoutes["GET /api/v1/venues/:venueId/field.svg"]).toBe("VenueFieldSvgResponse");
		expect(ApiRoutes["GET /api/v1/schedule"]).toBe("ScheduleDayResponse");
		expect(ApiRoutes["GET /api/v1/schedule/month/:month"]).toBe("ScheduleMonthResponse");
		expect(ApiRoutes["GET /api/v1/games/:gamePk"]).toBe("GameSnapshotResponse");
		expect(ApiRoutes["GET /api/v1/digest"]).toBe("DayDigestResponse");
		expect(ApiRoutes["GET /api/v1/search/highlights"]).toBe("SearchHighlightsResponse");
		expect(ApiRoutes["GET /api/v1/standings"]).toBe("StandingsResponse");
		expect(ApiRoutes["GET /api/v1/scoreboard/default-date"]).toBe("ScoreboardDefaultDateResponse");
		expect(ApiRoutes["GET /api/v1/me"]).toBe("MeResponse");
		expect(ApiRoutes["POST /api/v1/me/download"]).toBe("MeDownloadResponse");
		expect(ApiRoutes["GET /api/v1/me/download"]).toBe("MeDownloadResponse");
		expect(ApiRoutes["GET /api/v1/me/download/:downloadId"]).toBe("MeDownloadFileResponse");
		expect(ApiRoutes["POST /api/v1/me/delete"]).toBe("MeDeleteResponse");
		expect(ApiRoutes["GET /api/v1/me/settings"]).toBe("SettingsResponse");
		expect(ApiRoutes["GET /api/v1/sign-in"]).toBe("SignInConfigResponse");
		expect(ApiRoutes["POST /api/v1/sign-in"]).toBe("SignInResponse");
		expect(ApiRoutes["GET /api/v1/me/tier-override"]).toBe("TierOverrideResponse");
		expect(ApiRoutes["PUT /api/v1/me/tier-override"]).toBe("TierOverrideSetResponse");
		// Only the delete (S77), settings write (S6), sign-in hand-off (S116) and staging tier override (S215) routes take a body.
		expect(ApiRequestBodies).toEqual({
			"POST /api/v1/me/delete": "MeDeleteRequest",
			"PUT /api/v1/me/settings": "SettingsRequest",
			"POST /api/v1/sign-in": "SignInRequest",
			"PUT /api/v1/me/tier-override": "TierOverrideRequest",
			"POST /api/v1/clips/:mediaId/views": "ClipViewRequest",
			"PUT /api/v1/admin/ai-outputs/:outputId/correction": "AiCorrectionRequest",
		});
	});
});

describe("toMeResponse", () =>
{
	it("keeps only the wire fields of a stored user", () =>
	{
		const entitlements = entitlementsForTier("Backer");
		expect(toMeResponse({
			uid: "u1",
			email: "a@b.test",
			displayName: "A",
			patreonUserId: "p1",
			role: "member",
			entitlements,
			createdAt: "2024-07-04T00:00:00.000Z",
			updatedAt: "2024-07-04T00:00:00.000Z",
		})).toEqual({
			uid: "u1",
			email: "a@b.test",
			role: "member",
			entitlements,
		});
	});
});

/**
 * Never called — tsc type-checks a function body whether or not it runs (this
 * file is transformed, not type-checked, when vitest imports it; the real
 * proof is `pnpm --filter @bt/domain exec tsc --noEmit`).
 *
 * Proves each response alias is mutually assignable with its domain type
 * today: if a mapping function ever makes them diverge, one of these four
 * assignments starts failing to typecheck — which is exactly the point.
 */
function assertResponseAliasesStayInSync(
	schedule: ScheduleDay,
	scheduleResponse: ScheduleDayResponse,
	game: GameSnapshot,
	gameResponse: GameSnapshotResponse,
): void
{
	const a: ScheduleDayResponse = schedule;
	const b: ScheduleDay = scheduleResponse;
	const c: GameSnapshotResponse = game;
	const d: GameSnapshot = gameResponse;
	void a;
	void b;
	void c;
	void d;
}
void assertResponseAliasesStayInSync;

/** Same proof, routed through `ApiResponseFor` the way the handlers use it. */
function assertApiResponseForResolves(
	schedule: ApiResponseFor<"GET /api/v1/schedule">,
	game: ApiResponseFor<"GET /api/v1/games/:gamePk">,
): void
{
	const a: ScheduleDay = schedule;
	const b: GameSnapshot = game;
	void a;
	void b;
}
void assertApiResponseForResolves;
