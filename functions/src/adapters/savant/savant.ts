/**
 * The one adapter that composes Baseball Savant (ADR-031, S296): the only file in BT that imports `@bt/savant`. That name
 * is a link `pnpm install` makes (`functions/src/scripts/savant-link.ts`): the private package
 * (`jakelauer/baseball-theater-savant`, holding every request to a Savant host and every reading of its answers) when a
 * checkout of it is found, else the stub beside this file (`./stub/`), whose reads answer `null`. Either way its exports
 * are typed here as BT's `SavantPackage` port, so BT's typecheck fails on a package that no longer fits.
 *
 * `HttpMlbStatsClient` builds its two Savant reads from {@link composedSavant}, handing it its own fetch (built through
 * `withBtUserAgent`, law L19); the recorder and the identity check ask Savant only through it too. Tests compose a fake
 * package with hand-written answers instead (`functions/src/test/fake-savant.ts`), never the package's recordings.
 */
import type { SavantPackage } from "@bt/ports";
import * as savant from "@bt/savant";

/** The package this build composed: the private package, or the stub when a public checkout can't read it. */
export const composedSavant: SavantPackage = savant;

let logged = false;

/**
 * Says once per process (or Worker isolate) which package was composed, `{ event: "savant-composed", package }`, so a
 * deployed log shows whether Savant is asked at all. Called when the app is composed (`createWorkerApp`, which the
 * Worker, `pnpm dev` and the Node server share, on fixtures or live) and when the live client is built with the
 * composed package (the scripts that build one without the app).
 */
export function logSavantComposition(composed: SavantPackage = composedSavant): void
{
	if (logged) return;
	logged = true;
	console.info({
		event: "savant-composed",
		package: composed.SAVANT_PACKAGE,
	});
}
