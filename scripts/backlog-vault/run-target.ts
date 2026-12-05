/**
 * Target resolution and dependency/design chain computation for target-driven backlog runs
 * (`/backlog-run-through` and `/backlog-run-chain`, S313 ACs 2–3).
 *
 * Reuses the issue cache reader (`github.ts`: `readCache`, `cacheDir`, `itemsFromCache`, `trustedId`,
 * `statusOf`), triage checks (`triage.ts`: `isTriage`, `TRIAGE_LABEL`), and search ordering/dependency
 * helpers (`search.ts`: `openOrder`, `deps`, `item`; `doc-index.ts`: `OPEN`), so target runs share one
 * source of truth with `backlog:search` and `claims.ts` (ADR-025).
 *
 * CLI (from the repository root):
 *   node scripts/backlog-vault/run-target.ts resolve <target> [--json]
 *       exit 0 with the resolved item, exit 1 when ambiguous/refused/not-found, exit 2 on cache error
 *   node scripts/backlog-vault/run-target.ts chain <ID> [--json]
 *       prints the open items in the target's transitive depends_on + design chain in backlog order
 */

import { parseArgs } from "node:util";
import { OPEN } from "./doc-index.ts";
import type { CachedIssue, IssueCache } from "./github.ts";
import {
	cacheDir, itemsFromCache, NoCacheError, readCache, statusOf, trustedId,
} from "./github.ts";
import { isRunDirectly } from "./run-directly.ts";
import type { BacklogItem } from "./search.ts";
import {
	deps, item as findBacklogItem, openOrder,
} from "./search.ts";
import type { TextRecord } from "./text-records.ts";
import { fragmentsDir, readRecords } from "./text-records.ts";
import { isTriage, TRIAGE_LABEL } from "./triage.ts";

/** One resolved or candidate backlog item returned by {@link resolveTarget}. */
export interface TargetCandidate
{
	id: string;
	kind: "story" | "bug";
	issue: number;
	status: string;
	title: string;
}

/** Result of resolving a target expression from the issue cache (S313 AC 2). */
export type TargetResolution =
	| { ok: true;
		item: TargetCandidate }
	| { ok: false;
		kind: "ambiguous";
		reason: string;
		candidates: TargetCandidate[] }
	| { ok: false;
		kind: "refused";
		reason: string }
	| { ok: false;
		kind: "not-found";
		reason: string };

/** Convert a valid backlog `CachedIssue` with its trusted ID into a {@link TargetCandidate}. */
function toCandidate(issue: CachedIssue, id: string): TargetCandidate
{
	const story = id.startsWith("S");
	return {
		id,
		kind: story ? "story" : "bug",
		issue: issue.number,
		status: statusOf(issue),
		title: story ? issue.title.replace(/^S[0-9]+: /, "") : issue.title,
	};
}

/** Whether `issue` is treated as triage: either `isTriage` (untrusted filer, no trusted ID) or carries the `triage` label without an accepted create record. */
function isIssueTriage(issue: CachedIssue, cache: IssueCache, records: TextRecord[], id: string | undefined): boolean
{
	if (isTriage(issue, cache.trusted))
	{
		return true;
	}
	if (issue.labels.some((l) => l.name === TRIAGE_LABEL))
	{
		// Mirrors claims.ts claimable: an outside bug accepted in place has a create record and is no longer triage.
		const accepted = id !== undefined && records.some((r) => r.kind === "create" && r.id.toLowerCase() === id.toLowerCase());
		return !accepted;
	}
	return false;
}

/** Validate one matched `CachedIssue`: returns an accepted candidate or a refusal naming the exact reason. */
function validateIssue(
	issue: CachedIssue,
	cache: IssueCache,
	records: TextRecord[],
	getProblemsFor: (id: string) => string[],
): TargetResolution
{
	if (issue.pull_request !== undefined)
	{
		return {
			ok: false,
			kind: "refused",
			reason: `#${issue.number} is a pull request, not a story or bug`,
		};
	}
	const id = trustedId(issue, cache.trusted);
	if (isIssueTriage(issue, cache, records, id))
	{
		return {
			ok: false,
			kind: "refused",
			reason: `#${issue.number} is a triage issue and cannot be targeted until the owner accepts it`,
		};
	}
	if (id === undefined)
	{
		return {
			ok: false,
			kind: "refused",
			reason: `#${issue.number} is not a story or bug`,
		};
	}
	const status = statusOf(issue);
	if (status === "done")
	{
		return {
			ok: false,
			kind: "refused",
			reason: `${id} (#${issue.number}) is already done`,
		};
	}
	if (status === "superseded")
	{
		return {
			ok: false,
			kind: "refused",
			reason: `${id} (#${issue.number}) is superseded`,
		};
	}
	const problems = getProblemsFor(id);
	if (problems.length > 0)
	{
		return {
			ok: false,
			kind: "refused",
			reason: `${id} (#${issue.number}) is skipped by the backlog: ${problems.join("; ")}`,
		};
	}
	return {
		ok: true,
		item: toCandidate(issue, id),
	};
}

/**
 * Resolve a target string from the issue cache without guessing (S313 AC 2):
 * - Exact story or bug ID (`S264`, `s264`, `B962`, `b962`)
 * - Exact issue number (`#962` or `962`, which may be a story's or a bug's issue)
 * - Exact GitHub issue link (`https://github.com/jakelauer/baseball-theater/issues/962`)
 * - Words matched case-insensitively against issue titles (resolves only when exactly one open story or bug
 *   title matches; returns every matching open candidate when ambiguous).
 *
 * A target that is `done`, `superseded`, `triage`, or not a story or bug is refused with the reason.
 */
export function resolveTarget(cache: IssueCache, input: string, records: TextRecord[] = []): TargetResolution
{
	const trimmed = input.trim();
	if (!trimmed)
	{
		return {
			ok: false,
			kind: "not-found",
			reason: "target is empty",
		};
	}

	// Parse the cache at most once lazily per resolveTarget call so broad word queries never trigger O(matches) full scans.
	let parsed: ReturnType<typeof itemsFromCache> | undefined;
	let problemsById: Map<string, string[]> | undefined;
	const getParsed = () =>
	{
		if (!parsed)
		{
			parsed = itemsFromCache(cache, records);
		}
		return parsed;
	};
	const getProblemsFor = (id: string): string[] =>
	{
		if (!problemsById)
		{
			problemsById = new Map();
			for (const p of getParsed().problems)
			{
				if (p.id === undefined)
				{
					continue;
				}
				const key = p.id.toLowerCase();
				const list = problemsById.get(key) ?? [];
				if (!list.includes(p.message))
				{
					list.push(p.message);
				}
				problemsById.set(key, list);
			}
		}
		return problemsById.get(id.toLowerCase()) ?? [];
	};

	// 1. Exact story ID: S<N> / s<N> (no leading zero, matching github.ts trustedId).
	const storyMatch = /^[Ss]([1-9][0-9]*)$/.exec(trimmed);
	if (storyMatch)
	{
		const id = `S${storyMatch[1]}`;
		const trustedMatches = cache.issues.filter((i) => trustedId(i, cache.trusted) === id);
		if (trustedMatches.length > 1)
		{
			return {
				ok: false,
				kind: "refused",
				reason: `${id} is carried by more than one trusted issue (${trustedMatches.map((i) => `#${i.number}`).join(", ")})`,
			};
		}
		if (trustedMatches.length === 1)
		{
			return validateIssue(trustedMatches[0]!, cache, records, getProblemsFor);
		}
		// Check whether an untrusted or triage issue carries this title prefix, so we report triage rather than not-found.
		const untrusted = cache.issues.find((i) => i.pull_request === undefined && i.title.startsWith(`${id}: `));
		if (untrusted)
		{
			return validateIssue(untrusted, cache, records, getProblemsFor);
		}
		return {
			ok: false,
			kind: "not-found",
			reason: `no story ${id} found in the issue cache`,
		};
	}

	// 2. Exact bug ID: B<N> / b<N>.
	const bugMatch = /^[Bb]([1-9][0-9]*)$/.exec(trimmed);
	if (bugMatch)
	{
		const num = Number(bugMatch[1]);
		const issue = cache.issues.find((i) => i.number === num);
		if (!issue)
		{
			return {
				ok: false,
				kind: "not-found",
				reason: `no issue #${num} found in the issue cache for B${num}`,
			};
		}
		const validated = validateIssue(issue, cache, records, getProblemsFor);
		if (validated.ok && validated.item.id !== `B${num}`)
		{
			return {
				ok: false,
				kind: "refused",
				reason: `issue #${num} is ${validated.item.kind} ${validated.item.id}, not bug B${num}`,
			};
		}
		return validated;
	}

	// 3. GitHub issue link: https://github.com/<owner>/<repo>/issues/<N>.
	const linkMatch = /^https?:\/\/github\.com\/([^/]+\/[^/]+)\/issues\/([1-9][0-9]*)(?:\/)?(?:[?#].*)?$/i.exec(trimmed);
	if (linkMatch)
	{
		const repo = linkMatch[1]!;
		const num = Number(linkMatch[2]);
		if (cache.repo && repo.toLowerCase() !== cache.repo.toLowerCase())
		{
			return {
				ok: false,
				kind: "refused",
				reason: `issue link points to ${repo}, not ${cache.repo}`,
			};
		}
		const issue = cache.issues.find((i) => i.number === num);
		if (!issue)
		{
			return {
				ok: false,
				kind: "not-found",
				reason: `no issue #${num} found in the issue cache`,
			};
		}
		return validateIssue(issue, cache, records, getProblemsFor);
	}

	// 4. Exact issue number: #962 or 962.
	const numMatch = /^#?([1-9][0-9]*)$/.exec(trimmed);
	if (numMatch)
	{
		const num = Number(numMatch[1]);
		const issue = cache.issues.find((i) => i.number === num);
		if (!issue)
		{
			return {
				ok: false,
				kind: "not-found",
				reason: `no issue #${num} found in the issue cache`,
			};
		}
		return validateIssue(issue, cache, records, getProblemsFor);
	}

	// Reject malformed zero or leading-zero ID, issue number, and GitHub issue URL forms before word search.
	if (/^[Ss]0[0-9]*$/.test(trimmed))
	{
		return {
			ok: false,
			kind: "refused",
			reason: `"${trimmed}" is not a valid story ID (IDs start at 1 with no leading zeros)`,
		};
	}
	if (/^[Bb]0[0-9]*$/.test(trimmed))
	{
		return {
			ok: false,
			kind: "refused",
			reason: `"${trimmed}" is not a valid bug ID (IDs start at 1 with no leading zeros)`,
		};
	}
	if (/^#?0[0-9]*$/.test(trimmed))
	{
		return {
			ok: false,
			kind: "refused",
			reason: `"${trimmed}" is not a valid issue number (issue numbers start at 1 with no leading zeros)`,
		};
	}
	if (/^https?:\/\/github\.com\/[^/]+\/[^/]+\/issues\/0[0-9]*(?:\/)?(?:[?#].*)?$/i.test(trimmed))
	{
		return {
			ok: false,
			kind: "refused",
			reason: `"${trimmed}" is not a valid GitHub issue link (issue numbers start at 1 with no leading zeros)`,
		};
	}

	// 5. Words matched against issue titles (case-insensitive; every query word must appear in the title).
	const words = trimmed.toLowerCase().split(/\s+/).filter(Boolean);
	const titleMatches = (title: string) =>
	{
		const lower = title.toLowerCase();
		return words.every((w) => lower.includes(w));
	};

	const openCandidates: TargetCandidate[] = [];
	const refusedMatches: { issue: CachedIssue;
		reason: string }[] = [];

	for (const issue of cache.issues)
	{
		if (issue.pull_request !== undefined)
		{
			continue;
		}
		const id = trustedId(issue, cache.trusted);
		const stripped = id?.startsWith("S") ? issue.title.replace(/^S[0-9]+: /, "") : issue.title;
		if (!titleMatches(stripped))
		{
			continue;
		}
		const checked = validateIssue(issue, cache, records, getProblemsFor);
		if (checked.ok && OPEN.includes(checked.item.status))
		{
			openCandidates.push(checked.item);
		}
		else if (!checked.ok)
		{
			refusedMatches.push({
				issue,
				reason: checked.reason,
			});
		}
	}

	if (openCandidates.length === 1)
	{
		return {
			ok: true,
			item: openCandidates[0]!,
		};
	}

	if (openCandidates.length > 1)
	{
		// Order candidates by backlog openOrder when available, falling back to issue number.
		const ordered = openOrder(getParsed().items).map((i) => i.id);
		const rank = new Map(ordered.map((id, idx) => [id, idx]));
		openCandidates.sort((a, b) => (rank.get(a.id) ?? Number.MAX_SAFE_INTEGER) - (rank.get(b.id) ?? Number.MAX_SAFE_INTEGER) || a.issue - b.issue);
		return {
			ok: false,
			kind: "ambiguous",
			reason: `"${trimmed}" matches ${openCandidates.length} open backlog items; ask the owner which one`,
			candidates: openCandidates,
		};
	}

	if (refusedMatches.length === 1)
	{
		return {
			ok: false,
			kind: "refused",
			reason: refusedMatches[0]!.reason,
		};
	}

	if (refusedMatches.length > 1)
	{
		return {
			ok: false,
			kind: "refused",
			reason: `"${trimmed}" matches no open story or bug (matched ${refusedMatches.map((r) => r.reason).join("; ")})`,
		};
	}

	return {
		ok: false,
		kind: "not-found",
		reason: `no backlog item title matches "${trimmed}"`,
	};
}

/**
 * Compute the eligible chain for `/backlog-run-chain <item>` from the issue cache (S313 AC 3):
 * the target itself plus every item reachable from it through `depends_on` and `design` links,
 * followed transitively, with `done` (and `superseded`) items left out, returned in `search.ts openOrder`.
 *
 * Reuses `github.ts itemsFromCache` and `search.ts` (`item`, `deps`, `openOrder`). Recomputing this
 * after every merge and every applied review edit reflects added or dropped dependencies immediately.
 */
export function targetChain(cache: IssueCache, targetId: string, records: TextRecord[] = []): BacklogItem[]
{
	const { items } = itemsFromCache(cache, records);
	const root = findBacklogItem(items, targetId);
	if (!OPEN.includes(root.status))
	{
		return [];
	}

	const byId = new Map(items.map((i) => [i.id, i]));
	const visited = new Set<string>([root.id]);
	const queue: string[] = [root.id];

	while (queue.length > 0)
	{
		const currentId = queue.shift()!;
		const current = byId.get(currentId);
		if (!current || !OPEN.includes(current.status))
		{
			continue;
		}
		// Follow `depends_on` links via search.ts `deps`, plus `design` links from the item's fields block.
		const linked: BacklogItem[] = [
			...deps(items, currentId),
			...current.design.map((d) => byId.get(d)).filter((x): x is BacklogItem => x !== undefined),
		];
		for (const next of linked)
		{
			if (!visited.has(next.id) && OPEN.includes(next.status))
			{
				visited.add(next.id);
				queue.push(next.id);
			}
		}
	}

	return openOrder(items).filter((i) => visited.has(i.id));
}

/** CLI entry point: `run-target.ts resolve <target> [--json]` or `run-target.ts chain <ID> [--json]`. */
export function main(argv: string[], root = process.cwd(), env: Record<string, string | undefined> = process.env): number
{
	const { values, positionals } = parseArgs({
		args: argv,
		allowPositionals: true,
		options: {
			json: {
				type: "boolean",
			},
			root: {
				type: "string",
			},
		},
	});
	const targetRoot = values.root ?? root;
	const dir = cacheDir(targetRoot, env);
	const cache = readCache(dir);
	if (!cache)
	{
		throw new NoCacheError(dir);
	}
	const records = readRecords(fragmentsDir(env, targetRoot));
	const [command, ...rest] = positionals;
	if (command === "resolve")
	{
		const query = rest.join(" ");
		const res = resolveTarget(cache, query, records);
		if (values.json)
		{
			console.log(JSON.stringify(res, null, "\t"));
		}
		else if (res.ok)
		{
			console.log(`${res.item.id} #${res.item.issue} \`${res.item.status}\` ${res.item.title}`);
		}
		else
		{
			console.error(`run-target.ts resolve: ${res.reason}`);
			if (res.kind === "ambiguous")
			{
				for (const c of res.candidates)
				{
					console.error(`  - ${c.id} (#${c.issue}, ${c.status}): ${c.title}`);
				}
			}
		}
		return res.ok ? 0 : 1;
	}
	if (command === "chain")
	{
		const id = rest[0];
		if (!id)
		{
			console.error("usage: run-target.ts chain <ID> [--json]");
			return 2;
		}
		const chain = targetChain(cache, id, records);
		if (values.json)
		{
			console.log(JSON.stringify(chain.map((i) => ({
				id: i.id,
				kind: i.kind,
				status: i.status,
				priority: i.priority,
				title: i.title,
				issue: i.issue,
			})), null, "\t"));
		}
		else
		{
			for (const i of chain)
			{
				console.log(`${i.id} \`${i.status}\` p${i.priority} ${i.title} — #${i.issue ?? "?"}`);
			}
		}
		return 0;
	}
	console.error("usage: run-target.ts resolve <target> [--json] | chain <ID> [--json]");
	return 2;
}

if (isRunDirectly(import.meta.url))
{
	try
	{
		process.exitCode = main(process.argv.slice(2));
	}
	catch (error)
	{
		console.error(`run-target.ts: ${(error as Error).message}`);
		process.exitCode = 2;
	}
}
