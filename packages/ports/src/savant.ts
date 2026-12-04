import type { SavantPitch } from "@bt/domain/savant";

/**
 * Baseball Savant through the private package (ADR-031, S296): what BT asks of Savant, typed here so the package's
 * exports are checked against BT's typecheck. Every request to a Savant host and every reading of its answers live in
 * the package `@bt/savant`, kept in the private repository `jakelauer/baseball-theater-savant`; a public checkout
 * composes a stub of the same shape instead, whose reads answer `null` (as Savant answering nothing does). Only
 * `functions` composes either, through one adapter (`functions/src/adapters/savant/`).
 */

/** The answer a {@link SavantFetch} gives: the parts of a `Response` the package reads. */
export interface SavantResponse
{
	ok: boolean;
	status: number;
	text(): Promise<string>;
	json(): Promise<unknown>;
	body?: { cancel(): Promise<void> } | null;
}

/**
 * The fetch BT hands the package for every Savant request: BT's own, built through `withBtUserAgent`, so each request
 * names BT (law L19). The package makes no request of its own; it never calls the global `fetch`.
 */
export type SavantFetch = (input: string, init?: { headers?: Record<string, string> }) => Promise<SavantResponse>;

/** How a {@link SavantPackage} builds its reads: Savant's host, for a test that answers another one. */
export interface SavantReadsOptions
{
	baseUrl?: string;
}

/** The two reads BT asks of Savant, each answering `null` when Savant answers nothing usable, never a throw. */
export interface SavantReads
{
	/**
	 * Savant's figures for each pitch of a game (S103), only those MLB's feeds lack, each stamped with `version` (the
	 * time of this pull); null when the call fails, can't be parsed or lists no pitch.
	 */
	fetchSavantGameFeed(gamePk: number, version: number): Promise<SavantPitch[] | null>;
	/**
	 * A ballpark's field drawing (S105) for MLB's venue id, the SVG text as Savant sent it, unsanitized; null when Savant
	 * has none for the venue, the call fails or the answer isn't an SVG. The caller sanitizes it (`sanitizeFieldSvg`).
	 */
	fetchVenueField(venueId: number): Promise<string | null>;
}

/** One of Savant's answers as the recorder keeps it: the file name it is written under and its text, verbatim. */
export interface SavantRecording
{
	name: string;
	text: string;
}

/** What one identity-check request to Savant was answered: the URL asked and the status. */
export interface SavantIdentityAnswer
{
	url: string;
	status: number;
}

/**
 * The package's exports as BT composes them (ADR-031): the real package (`kind` "package") or the stub ("stub"). Each
 * function takes the fetch BT hands it ({@link SavantFetch}).
 */
export interface SavantPackage
{
	/** "package" for the private package, "stub" for the public checkout's stand-in, which answers nothing. */
	readonly SAVANT_PACKAGE: "package" | "stub";
	/** The reads ingest asks (S103's game feed, S105's field drawings), sent through `fetchImpl`. */
	createSavantReads(fetchImpl: SavantFetch, options?: SavantReadsOptions): SavantReads;
	/** The fixture recorder's Savant answers for one game (S14, S103), verbatim; none from the stub. Rejects on a non-OK answer. */
	recordSavantGame(fetchImpl: SavantFetch, gamePk: number): Promise<SavantRecording[]>;
	/** S254's live identity check: one request per Savant source, as the reads make it; none from the stub. */
	checkSavantIdentity(fetchImpl: SavantFetch, gamePk: number): Promise<SavantIdentityAnswer[]>;
	/**
	 * The private checkout's recordings folder, where the recorder writes Savant's answers; null from the stub. A function,
	 * not a constant, so a Worker bundle (which has no file paths) never works it out at load.
	 */
	savantRecordingsDir(): string | null;
}
