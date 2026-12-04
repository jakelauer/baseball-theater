/**
 * The stub of `@bt/savant` (ADR-031, S296): what a public checkout composes when it can't read the private package
 * (`jakelauer/baseball-theater-savant`), linked by `functions/src/scripts/savant-link.ts`. Every read answers `null`,
 * as Savant answering nothing does today, which S103's pull (`mergeSavantPitches` keeps what is stored) and S105's keep
 * (`keepVenueFields` keeps no drawing) already handle; so the app runs, its tests pass and its design captures read the
 * `savant` figures kept in the projected game files, while it simply asks Savant nothing. It sends no request: it never
 * calls the fetch it is handed. Its exports have the shape of BT's `SavantPackage` port, which the adapter checks.
 */
import type {
	SavantFetch, SavantIdentityAnswer, SavantReads, SavantReadsOptions, SavantRecording,
} from "@bt/ports";

/** Which package BT composed: the stub (the private package says "package"). */
export const SAVANT_PACKAGE = "stub" as const;

/** Reads that answer `null`: no request is sent, as a public checkout has nothing to ask Savant with. */
export function createSavantReads(_fetchImpl: SavantFetch, _options?: SavantReadsOptions): SavantReads
{
	return {
		fetchSavantGameFeed: async () => null,
		fetchVenueField: async () => null,
	};
}

/** No recordings: the recorder skips Savant without the package and says so. */
export async function recordSavantGame(_fetchImpl: SavantFetch, _gamePk: number): Promise<SavantRecording[]>
{
	return [];
}

/** No identity check: the check skips Savant without the package and says so. */
export async function checkSavantIdentity(_fetchImpl: SavantFetch, _gamePk: number): Promise<SavantIdentityAnswer[]>
{
	return [];
}

/** No recordings folder: Savant's answers are recorded only into the private checkout. */
export function savantRecordingsDir(): string | null
{
	return null;
}
