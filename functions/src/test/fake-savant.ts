/**
 * A fake Savant package for tests (ADR-031, S296): the `SavantPackage` port with hand-written answers, never the private
 * package's recordings. Like the real package it makes no request of its own: each read sends one request through the
 * fetch it is handed (the HTTP client's, built through `withBtUserAgent`), so a test sees each Savant request name BT and
 * a refusal answered after one request (law L19); a non-OK answer reads as nothing, as the real package's does. Its
 * requests go to {@link FAKE_SAVANT_BASE_URL} (or the `baseUrl` it is given), a host no real request names.
 */
import type { SavantPitch } from "@bt/domain/savant";
import type {
	SavantFetch, SavantPackage, SavantReadsOptions,
} from "@bt/ports";

/** Where the fake sends its requests unless given another base URL. */
export const FAKE_SAVANT_BASE_URL = "https://savant.fake.test";

/** A hand-written pitch the fake answers by default: one tracked swing. */
export const FAKE_SAVANT_PITCH: Omit<SavantPitch, "version"> = {
	playId: "fake-savant-pitch",
	atBatIndex: 0,
	batSpeed: 70,
};

/** A hand-written drawing the fake answers by default: an SVG with one path. */
export const FAKE_FIELD_SVG = "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 250 250\"><path d=\"M125 225L25 125L125 25L225 125Z\"/></svg>";

/** What the fake answers: each read's hand-written answer by its key, and where the recorder may write (none by default). */
export type FakeSavantAnswers = {
	pitches?: (gamePk: number) => Omit<SavantPitch, "version">[] | null;
	field?: (venueId: number) => string | null;
	recordingsDir?: string | null;
};

/** The fake game feed's URL for a game (the recorder's and the identity check's request too). */
export function fakeGameFeedUrl(gamePk: number, baseUrl = FAKE_SAVANT_BASE_URL): string
{
	return `${baseUrl}/game-feed/${gamePk}`;
}

/** The fake field drawing's URL for a venue. */
export function fakeFieldUrl(venueId: number, baseUrl = FAKE_SAVANT_BASE_URL): string
{
	return `${baseUrl}/field/${venueId}.svg`;
}

/** A fake Savant package answering `answers` after one request each through the fetch it is handed. */
export function fakeSavant(answers: FakeSavantAnswers = {}): SavantPackage
{
	return {
		SAVANT_PACKAGE: "package",
		createSavantReads(fetchImpl: SavantFetch, options: SavantReadsOptions = {})
		{
			const baseUrl = options.baseUrl ?? FAKE_SAVANT_BASE_URL;
			return {
				async fetchSavantGameFeed(gamePk, version)
				{
					try
					{
						const response = await fetchImpl(fakeGameFeedUrl(gamePk, baseUrl), {
							headers: {
								accept: "application/json",
							},
						});
						if (!response.ok) return null;
						const pitches = answers.pitches ? answers.pitches(gamePk) : [FAKE_SAVANT_PITCH];
						// Keys in the order the real package maps them (playId, atBatIndex, version, then the figures).
						return pitches && pitches.length > 0 ? pitches.map(({
							playId, atBatIndex, ...figures
						}) => ({
							playId,
							atBatIndex,
							version,
							...figures,
						})) : null;
					}
					catch
					{
						return null;
					}
				},
				async fetchVenueField(venueId)
				{
					try
					{
						const response = await fetchImpl(fakeFieldUrl(venueId, baseUrl), {
							headers: {
								accept: "image/svg+xml",
							},
						});
						if (!response.ok) return null;
						return answers.field ? answers.field(venueId) : FAKE_FIELD_SVG;
					}
					catch
					{
						return null;
					}
				},
			};
		},
		async recordSavantGame(fetchImpl, gamePk)
		{
			const url = fakeGameFeedUrl(gamePk);
			const response = await fetchImpl(url, {
				headers: {
					accept: "application/json",
				},
			});
			if (!response.ok) throw new Error(`HTTP ${response.status} for ${url}`);
			return [{
				name: `savant-gf-${gamePk}.json`,
				text: await response.text(),
			}];
		},
		async checkSavantIdentity(fetchImpl, gamePk)
		{
			const url = fakeGameFeedUrl(gamePk);
			const response = await fetchImpl(url, {
				headers: {
					accept: "application/json",
				},
			});
			return [{
				url,
				status: response.status,
			}];
		},
		savantRecordingsDir: () => answers.recordingsDir ?? null,
	};
}

/**
 * A Savant package that asks nothing and answers nothing, as the stub does: for a test whose client must behave the same
 * whichever package the checkout composed (the recorded client, `./recorded-mlb.ts`).
 */
export const SILENT_SAVANT: SavantPackage = {
	SAVANT_PACKAGE: "stub",
	createSavantReads: () => ({
		fetchSavantGameFeed: async () => null,
		fetchVenueField: async () => null,
	}),
	recordSavantGame: async () => [],
	checkSavantIdentity: async () => [],
	savantRecordingsDir: () => null,
};
