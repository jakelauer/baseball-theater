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
 * campaign id are set (`members` is given), no completed snapshot is stored, no 401 or 403 has stopped it and no 429's
 * wait is running: at most {@link PATREON_SNAPSHOT_PAGES_PER_TICK} pages, from the stored cursor, each page's members
 * who ever paid (`patreonMemberEverPaid`, the owner's *"Only those who paid (Recommended)"*) written as it arrives, then
 * the next cursor stored, or the completion record with the last page. Once complete it asks Patreon nothing again,
 * even with the token still set. Nothing is retried inside a tick: a 429 or a 5xx ends it (after a 429, the next ask
 * waits for its retry time), a 401 or 403 stops the job and is logged once. A page read twice (its cursor stored only
 * after its rows) changes nothing, since the upsert keeps each row's first read time (ADR-022).
 *
 * Log lines carry counts and statuses only, never a Patreon user id or any member's figure (law P5).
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
 * `player-ids`), and this job is the tenth. Two pages also keep BT far inside Patreon's per-client rate limits.
 */
export const PATREON_SNAPSHOT_PAGES_PER_TICK = 2;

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

/** One tick of the snapshot job (see the module comment). */
export async function runPatreonSnapshot(deps: PatreonSnapshotDeps): Promise<void>
{
	const now = deps.now?.() ?? new Date();
	const at = now.toISOString();
	const aged = await deps.snapshot.deleteReadBefore(patreonSnapshotAgeOutLine(now));
	if (aged > 0) console.log(`${LOG}: ${aged} rows aged out`);
	const { members } = deps;
	if (!members) return;
	const progress = await deps.snapshot.progress();
	if (progress.completedAt !== null || progress.refusedStatus !== null) return;
	if (progress.notBefore !== null && at < progress.notBefore) return;
	let cursor = progress.cursor;
	for (let page = 0; page < (deps.pagesPerTick ?? PATREON_SNAPSHOT_PAGES_PER_TICK); page++)
	{
		const answer = await members.readPage(cursor);
		if (answer.kind === "refused")
		{
			if (await deps.snapshot.refuse(answer.status)) console.warn(`${LOG}: Patreon refused the read (${answer.status}); the job has stopped`);
			return;
		}
		if (answer.kind === "later")
		{
			if (answer.retryAfterSeconds !== null)
			{
				await deps.snapshot.waitUntil(new Date(now.getTime() + answer.retryAfterSeconds * 1000).toISOString());
			}
			console.warn(`${LOG}: Patreon answered ${answer.status}; asked again on a later tick`);
			return;
		}
		const kept = answer.members.filter((member) => patreonMemberEverPaid(member));
		await deps.snapshot.upsertMembers(kept, at);
		if (answer.next === null)
		{
			const count = await deps.snapshot.complete(at);
			console.log(`${LOG}: complete, ${count} members kept`);
			return;
		}
		await deps.snapshot.advance(answer.next);
		cursor = answer.next;
		console.log(`${LOG}: page read, ${kept.length} of ${answer.members.length} members kept`);
	}
}
