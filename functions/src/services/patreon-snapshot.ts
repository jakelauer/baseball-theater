/**
 * The Patreon members snapshot job (S298 AC 5–6), one step of the per-minute cron in its own scope
 * (`functions/src/worker.ts`, job `patreon-snapshot`).
 *
 * Why: the owner plans to retire BT's Patreon tiers, after which Patreon names no tier for anyone (S258's
 * `**Patreon API check:**`), so BT reads its campaign's members once, before then, for S259 to recognise a backer who
 * links Patreon later. Owner, 2026-12-03: *"Yes, snapshot first (Recommended)"*, its option reading *"a new story reads
 * every member of BT's Patreon campaign once with your creator token (Patreon user id, tier, status, lifetime support,
 * pledge start) before you retire the tiers; S259 then reads a linking fan's old tier from it; rows are deleted once
 * claimed and the rest age out after a set time."*
 *
 * Each tick: first the age-out, one delete of every row read more than `PATREON_SNAPSHOT_RETENTION_DAYS` ago (the
 * owner's *"One year (Recommended)"*), whether or not the read can run. Then, only while the creator's token and the
 * campaign id are set (`members` is given), no completed snapshot is stored, no refusal of these credentials has
 * stopped it and no 429's wait is running: at most {@link PATREON_SNAPSHOT_PAGES_PER_TICK} pages, from the stored
 * cursor, each page's members who ever paid (`patreonMemberEverPaid`, the owner's *"Only those who paid
 * (Recommended)"*) written as it arrives, then the next cursor stored, or the completion record with the last page.
 * Once complete it asks Patreon nothing again, even with the token still set. Nothing is retried inside a tick: a 429
 * or a 5xx ends it (after a 429, the next ask waits for its retry time, however long), and a 401, 403 or 404 (a refused
 * token, a wrong campaign id) stops the job, logged once, until the token or campaign id changes (the refusal is stored
 * with `credentialsFingerprint`'s digest, never the values). A page read twice (its cursor stored only after its rows)
 * changes nothing, since the upsert keeps each row's first read time (ADR-022).
 *
 * Log lines carry counts and statuses only, never a Patreon user id or any member's figure (law P5). So does a
 * failure: every database statement and Patreon read goes through {@link withoutData}, since drizzle's query error
 * quotes the statement's parameters (a page's members) and a JSON parse error quotes the body, and the runtime logs
 * whatever `waitUntil`'s promise rejects with.
 */
import { patreonMemberEverPaid, patreonSnapshotAgeOutLine } from "@bt/domain";
import type { PatreonCampaignMembers, PatreonSnapshotRepository } from "@bt/ports";

/**
 * Pages asked a tick: 2, so 2 Patreon requests (at most 2,000 members) and at most 6 database statements a tick (the
 * age-out, the progress read, and each page's write and cursor), and a campaign of a few thousand members is read in a
 * few minutes. It assumes the Worker's subrequest limit per invocation, which every cron job's scope shares: 50 on
 * Workers Free, 10,000 on Workers Paid (read 2026-12-03, developers.cloudflare.com/workers/platform/limits/), counting
 * each database statement as one even if it isn't. That leaves the other cron jobs nearly all of it: since S237
 * (`63d57356`) there are nine other scopes in `functions/src/worker.ts` (`ingest-start`, `month-refresh`,
 * `game-recheck`, `edge-purge-retry`, `extras-repair` with at most 4 MLB requests, `player-facts`,
 * `pitch-type-results`, `player-percentiles` (two statements when idle, a third when a ranking is due) and
 * `player-ids`), and this job is the tenth; S176 added an eleventh, `ai-failure-reports` (one statement when no day is
 * owed). Two pages also keep BT far inside Patreon's per-client rate limits.
 */
export const PATREON_SNAPSHOT_PAGES_PER_TICK = 2;

/**
 * The latest `notBefore` a 429 can set: the last instant `toISOString` writes with a four-digit year. The job compares
 * ISO times as text, and a later year is written `+0XXXXX-…`, which sorts before `"2026-…"` and would let the job ask
 * at once, while a wait past what a `Date` holds throws. Every wait Patreon gives is honoured (AC 5: *"not before its
 * `Retry-After`"*); only one this long, which no real 429 asks, is clamped here, and the job stays parked.
 */
export const PATREON_SNAPSHOT_LATEST_WAIT = "9999-12-31T23:59:59.999Z";

const LATEST_WAIT_MS = Date.parse(PATREON_SNAPSHOT_LATEST_WAIT);

/** A wait longer than this is logged (as a number of seconds), so the owner sees a parked job. */
const LONG_WAIT_SECONDS = 24 * 60 * 60;

/** What the job needs: the store, and the creator's read when the token and campaign id are set (none otherwise). */
export type PatreonSnapshotDeps = {
	snapshot: PatreonSnapshotRepository;
	members?: PatreonCampaignMembers;
	/** The clock (tests pass a fake one). */
	now?: () => Date;
	/** {@link PATREON_SNAPSHOT_PAGES_PER_TICK} unless a test sets another cap. */
	pagesPerTick?: number;
};

const LOG = "patreon snapshot";

/**
 * Runs `step` (a database statement or a Patreon read), and on failure rejects with `what` and counts only, never the
 * error it caught nor that error as a `cause`: either may quote members' data (see the module comment). An HTTP status
 * the adapter put on its error (an integer, `status`) is kept, since a number names no member and tells the owner why
 * the job keeps failing (a 400 BT's request caused, say).
 */
async function withoutData<T>(what: string, step: () => Promise<T>): Promise<T>
{
	try
	{
		return await step();
	}
	catch (error)
	{
		const status = typeof error === "object" && error !== null && "status" in error ? error.status : undefined;
		throw new Error(`${LOG}: ${what} failed${Number.isInteger(status) ? ` (Patreon answered ${String(status)})` : ""}`);
	}
}

/** One tick of the snapshot job (see the module comment). */
export async function runPatreonSnapshot(deps: PatreonSnapshotDeps): Promise<void>
{
	const now = deps.now?.() ?? new Date();
	const at = now.toISOString();
	const { snapshot } = deps;
	const aged = await withoutData("the age-out", () => snapshot.deleteReadBefore(patreonSnapshotAgeOutLine(now)));
	if (aged > 0) console.log(`${LOG}: ${aged} rows aged out`);
	const { members } = deps;
	if (!members) return;
	const progress = await withoutData("reading the progress", () => snapshot.progress());
	if (progress.completedAt !== null) return;
	if (progress.refusedStatus !== null && progress.refusedFingerprint === await members.credentialsFingerprint()) return;
	if (progress.notBefore !== null && at < progress.notBefore) return;
	let cursor = progress.cursor;
	for (let page = 0; page < (deps.pagesPerTick ?? PATREON_SNAPSHOT_PAGES_PER_TICK); page++)
	{
		const asked = cursor;
		const answer = await withoutData("reading a page", () => members.readPage(asked));
		if (answer.kind === "refused")
		{
			const fingerprint = await members.credentialsFingerprint();
			if (await withoutData("recording the refusal", () => snapshot.refuse(answer.status, fingerprint)))
			{
				console.warn(`${LOG}: Patreon refused the read (${answer.status}); the job has stopped until the token or campaign id changes`);
			}
			return;
		}
		if (answer.kind === "later")
		{
			const wait = answer.retryAfterSeconds;
			if (wait !== null)
			{
				// Compared in milliseconds before a Date is made: a wait past what a Date holds would throw first.
				const until = now.getTime() + wait * 1000;
				const notBefore = until < LATEST_WAIT_MS ? new Date(until).toISOString() : PATREON_SNAPSHOT_LATEST_WAIT;
				await withoutData("recording the wait", () => snapshot.waitUntil(notBefore));
				if (wait > LONG_WAIT_SECONDS) console.warn(`${LOG}: Patreon asked BT to wait ${Math.round(wait)} s`);
			}
			console.warn(`${LOG}: Patreon answered ${answer.status}; asked again on a later tick`);
			return;
		}
		const kept = answer.members.filter((member) => patreonMemberEverPaid(member));
		await withoutData(`writing a page of ${kept.length} members`, () => snapshot.upsertMembers(kept, at));
		const skipped = answer.skipped > 0 ? `, ${answer.skipped} named no user` : "";
		const next = answer.next;
		if (next === null)
		{
			const count = await withoutData("recording the completion", () => snapshot.complete(at));
			console.log(`${LOG}: complete, ${count} members kept${skipped}`);
			return;
		}
		await withoutData("storing the cursor", () => snapshot.advance(next));
		cursor = next;
		console.log(`${LOG}: page read, ${kept.length} of ${answer.members.length} members kept${skipped}`);
	}
}
