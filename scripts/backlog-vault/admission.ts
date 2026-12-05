/**
 * Read-only run admission advisory. Windows, dependencies and claimed scope are deterministic;
 * claims.ts still authorizes each dispatch after the coordinator settles owner-only conditions.
 */
import { resolve } from "node:path";
import { parseArgs } from "node:util";
import { resolveForLedger } from "./backlog-dir.ts";
import {
	claimable, claimBarrierFlags, compareClaim, hotKeys, isInterrupted, makeClaim,
	normalizeEntries, pathsOverlap, readClaims, readRunJournal,
} from "./claims.ts";
import type { Claim, RunJournal } from "./claims.ts";
import {
	cacheDir, itemsFromCache, readCache,
} from "./github.ts";
import { runProgress } from "./runs.ts";
import { openOrder } from "./search.ts";
import type { BacklogItem } from "./search.ts";
import { readRecords } from "./text-records.ts";

export type Gate = "open" | "bugs-only" | "closed";

type Candidate = {
	id: string;
	members: string[];
	stackOn?: string;
	files: string[];
	barrier: boolean;
	mergeAfter: string[];
};

/** Return at most one candidate. A fresh snapshot must be consulted after each dispatch. */
export function admit(
	journal: RunJournal,
	items: BacklogItem[],
	claims: Claim[],
	gate: Gate,
	fence: (files: string[]) => { files: string[];
		flags: boolean[] },
	check: (id: string) => string | undefined,
): { state: string;
	candidate?: Candidate;
	skipped?: { id: string;
		reason: string }[] }
{
	const progress = runProgress(journal);
	const active = new Set([...progress.inFlight, ...claims.map((claim) => claim.id)]);
	if (gate === "closed" || isInterrupted(journal))
	{
		return {
			state: "closed",
		};
	}
	if (progress.started.length >= progress.n || active.size >= journal.c)
	{
		return {
			state: "at-capacity",
		};
	}
	if (progress.inFlight.some((id) => !claims.some((claim) => claim.id === id)))
	{
		return {
			state: "reconcile-claims",
		};
	}

	if (claims.some((claim) => claim.barrier))
	{
		return {
			state: "waiting-for-barrier",
		};
	}

	const known = new Map(items.map((item) => [item.id, item]));
	const seen = new Set([...progress.started, ...progress.finished, ...progress.parked, ...progress.setAside, ...active]);
	const done = (id: string) => known.get(id)?.kind === "story" && known.get(id)?.status === "done";
	const skipped: { id: string;
		reason: string }[] = [];
	const groups = new Set<string>();
	for (const item of openOrder(items))
	{
		if (item.status !== "todo" || seen.has(item.id) || (gate === "bugs-only" && item.kind === "story"))
		{
			continue;
		}
		const group = item.kind === "bug" ? item.group : undefined;
		if (group && groups.has(group))
		{
			continue;
		}
		if (group)
		{
			groups.add(group);
		}
		const members = group ? items.filter((i) => i.kind === "bug" && i.group === group && i.status === "todo")
			.sort((a, b) => Number(a.id.slice(1)) - Number(b.id.slice(1))) : [item];
		const id = members[0]!.id;
		const unavailable = members.some((i) => seen.has(i.id) || i.design.some((design) => !done(design)))
			|| (group !== undefined && items.some((i) => i.kind === "bug" && i.group === group && (i.status === "doing" || i.status === "blocked")));
		const waiting = [...new Set(members.flatMap((i) => i.dependsOn.filter((dependency) => !done(dependency))))];
		const parent = waiting.length === 1 && progress.inFlight.includes(waiting[0]!) ? waiting[0] : undefined;
		if (unavailable || (waiting.length > 0 && !parent))
		{
			skipped.push({
				id,
				reason: unavailable ? "member or design unavailable" : `waiting for ${waiting.join(", ")}`,
			});
			continue;
		}
		const { files, flags } = fence(members.flatMap((i) => i.scopeFiles));
		const claim = makeClaim(id, {
			files,
		}, flags);
		const comparison = compareClaim(claim, claims);
		if (comparison.barrier.length > 0)
		{
			return {
				state: "waiting-for-barrier",
				skipped: [...skipped, {
					id,
					reason: comparison.barrier[0]!,
				}],
			};
		}
		// A broad directory that merely contains a hot file does not prove the overlap is limited to it.
		const overlaps = (a: string, b: string) => pathsOverlap(a, b) && (a !== b || hotKeys(a).length === 0);
		const shared = claims.find((other) => other.id !== parent && files.some((a) => other.files.some((b) => overlaps(a, b))));
		const reason = shared ? `scope overlaps ${shared.id}` : members.map((i) => check(i.id)).find(Boolean);
		if (reason)
		{
			skipped.push({
				id,
				reason,
			});
			continue;
		}
		return {
			state: "candidate",
			candidate: {
				id,
				members: members.map((i) => i.id),
				stackOn: parent,
				files,
				barrier: claim.barrier,
				mergeAfter: comparison.mergeAfter,
			},
			skipped,
		};
	}
	return {
		state: "no-candidate",
		skipped,
	};
}

/** Read one local admission snapshot. No issue, journal, claim or checkout writes. */
export function main(argv: string[]): string
{
	const { values } = parseArgs({
		args: argv,
		options: {
			root: {
				type: "string",
				default: process.cwd(),
			},
			gate: {
				type: "string",
			},
		},
	});
	const gate = values.gate;
	if (gate !== "open" && gate !== "bugs-only" && gate !== "closed")
	{
		throw new Error("provide --gate open|bugs-only|closed from the current review and owner state");
	}
	const root = resolve(values.root);
	const cache = readCache(cacheDir(root));
	const journal = readRunJournal(root);
	const recordsDir = resolveForLedger(root).records;
	if (!cache || !journal || !recordsDir)
	{
		throw new Error("admission needs a synchronized issue cache, records and an active run");
	}
	const records = readRecords(resolve(root, recordsDir));
	const { items } = itemsFromCache(cache, records);
	const result = admit(journal, items, readClaims(root), gate, (paths) =>
	{
		const files = normalizeEntries(root, paths);
		return {
			files,
			flags: claimBarrierFlags(root, files),
		};
	}, (id) => claimable(cache, id, records).error);
	return JSON.stringify({
		run: journal.id,
		...result,
		skipped: result.skipped?.slice(0, 12),
		skippedCount: result.skipped?.length,
	}, null, 2);
}

if (import.meta.main)
{
	try
	{
		console.log(main(process.argv.slice(2)));
	}
	catch (error)
	{
		console.error(`admission: ${(error as Error).message}`);
		process.exitCode = 1;
	}
}
