import { setTimeout as delay } from "node:timers/promises";
import { admit } from "../admission.ts";
import { makeClaim } from "../claims.ts";
import type { RunEvent } from "../claims.ts";
import {
	ancestors, git, items, ref, target,
} from "./fixture.ts";
import type {
	Fixture, ReviewExecutor, ReviewState, WorkExecutor,
} from "./fixture.ts";
import type { Store } from "./store.ts";
import type {
	Job, Profile, Run,
} from "./store.ts";

const maxFixes = 2;
const settled = (job: Job) => job.phase === "parked" || job.phase === "merged";
type Checkpoint = (effect: "review-receipt" | "pr-ref" | "merge-ref", job: Job) => void;

/** Use the existing admission rules with the durable fixture run as their input. */
function admitOne(run: Run, store: Store, fixture: Fixture): boolean
{
	const events: RunEvent[] = run.jobs.flatMap((job) =>
	{
		const started = {
			kind: "item-start",
			id: job.id,
			at: run.startedAt,
		};
		if (!settled(job))
		{
			return [started];
		}
		return [started, {
			...started,
			kind: job.phase === "parked" ? "park" : "merged",
		}];
	});
	const backlog = items();
	const done = new Set(run.jobs.filter((job) => job.phase === "merged").map((job) => job.id));
	for (const item of backlog)
	{
		if (done.has(item.id))
		{
			item.status = "done";
		}
	}
	const claims = run.jobs.filter((job) => !settled(job)).map((job) => job.claim);
	const { candidate } = admit({
		id: "fixture",
		n: run.limit,
		c: run.parallel,
		startedAt: run.startedAt,
		events,
	}, backlog, claims, "open",
	(files) => ({
		files,
		flags: files.map(() => false),
	}),
	(id) => backlog.find((item) => item.id === id)?.dependsOn.some((parent) => !done.has(parent)) ? "waiting for landed dependency" : undefined);
	if (!candidate)
	{
		return false;
	}
	const base = git(fixture.repo, "rev-parse", target);
	const claim = makeClaim(candidate.id, {
		files: candidate.files,
	}, candidate.files.map(() => false));
	store.save({
		id: candidate.id,
		claim,
		phase: "worktree",
		base,
		head: base,
		fixes: 0,
	}, "claimed");
	return true;
}

function reviewAtHead(fixture: Fixture, job: Job): ReviewState
{
	const review = fixture.review(job);
	if (review.head !== job.head || review.base !== job.base)
	{
		throw new Error("review scope changed");
	}
	return review;
}

function landStep(fixture: Fixture, store: Store, job: Job, checkpoint?: Checkpoint): void
{
	const repo = fixture.repo;
	const pr = `refs/bt-orchestrator/pr/${job.id}`;
	const remoteHead = ref(repo, pr);
	const current = git(repo, "rev-parse", target);
	// A crash after the compare-and-swap leaves the target as the authoritative evidence of landing.
	if (job.phase === "land" && job.verified === job.head && job.review && remoteHead === job.head && ancestors(repo, job.head, current))
	{
		store.save({
			...job,
			phase: "merged",
		}, "merged", job.head);
		return;
	}
	const review = reviewAtHead(fixture, job);
	if (job.verified !== job.head || review.id !== job.review || review.state !== "complete" || review.pending.length)
	{
		store.save({
			...job,
			phase: "verify",
			verified: undefined,
			review: undefined,
		}, "gate-invalidated");
		return;
	}
	if (current !== job.base)
	{
		store.save({
			...job,
			phase: "retarget",
			retarget: current,
		}, "target-advanced", current);
		return;
	}
	switch (job.phase)
	{
		case "open":
			if (remoteHead !== job.head)
			{
				if (remoteHead && !ancestors(repo, remoteHead, job.head))
				{
					throw new Error("simulated PR ref changed unexpectedly");
				}
				git(repo, "update-ref", pr, job.head, remoteHead ?? "0".repeat(job.head.length));
				checkpoint?.("pr-ref", job);
			}
			store.save({
				...job,
				phase: "ci",
			}, "pr-open", job.head);
			break;
		case "ci":
			if (remoteHead !== job.head)
			{
				throw new Error("simulated PR head changed before CI");
			}
			fixture.verify(job);
			store.save({
				...job,
				phase: "land",
			}, "ci-passed", job.head);
			break;
		case "land":
			if (remoteHead !== job.head)
			{
				throw new Error("simulated PR head changed before landing");
			}
			git(repo, "update-ref", target, job.head, job.base);
			checkpoint?.("merge-ref", job);
			store.save({
				...job,
				phase: "merged",
			}, "merged", job.head);
			break;
	}
}

async function step(fixture: Fixture, store: Store, job: Job, signal: AbortSignal, checkpoint?: Checkpoint, executor?: ReviewExecutor, worker?: WorkExecutor): Promise<void>
{
	switch (job.phase)
	{
		case "worktree":
		{
			const head = fixture.worktree(job);
			if (head !== job.base)
			{
				throw new Error("existing worktree does not match the claim");
			}
			store.save({
				...job,
				phase: "implement",
			}, "worktree-ready");
			break;
		}
		case "implement":
		{
			const complete = fixture.completedWork(job);
			let proposed;
			if (!complete)
			{
				store.note("worker-attempt", job.id, job.head);
				if (worker)
				{
					const key = fixture.workerKey(job);
					if (store.hasAttempt("live-worker-started", job.id, key))
					{
						throw new Error("live worker outcome is uncertain; inspect the saved Claude session");
					}
					store.note("live-worker-started", job.id, key);
					const request = fixture.workRequest(job);
					proposed = await worker(request, signal);
					store.note("worker-usage", job.id, JSON.stringify({
						session: proposed.session,
						model: proposed.model,
						requested_model: request.model,
						requested_effort: request.effort,
						duration_ms: proposed.duration_ms,
						usage: proposed.usage,
					}));
				}
			}
			const head = complete ?? await fixture.implement(job, signal, proposed?.content);
			store.save({
				...job,
				phase: "verify",
				head,
			}, "worker-completed", head);
			break;
		}
		case "verify":
			fixture.verify(job);
			store.save({
				...job,
				phase: "review",
				verified: job.head,
			}, "verified", job.head);
			break;
		case "review":
		{
			const review = reviewAtHead(fixture, job);
			const next = review.pending[0];
			if (next)
			{
				store.note("review-attempt", job.id, next);
				let report;
				if (executor)
				{
					const key = `${review.id}:${next}`;
					if (store.hasAttempt("live-review-started", job.id, key))
					{
						throw new Error("live review outcome is uncertain; inspect the saved Claude session");
					}
					const request = fixture.request(job, review, next);
					store.note("live-review-started", job.id, key);
					report = await executor(request, signal);
					store.note("review-usage", job.id, JSON.stringify({
						plan: review.id,
						slot: next,
						session: report.reviewer,
						model: report.model,
						requested_model: request.model,
						requested_effort: request.effort,
						duration_ms: report.duration_ms,
						usage: report.usage,
					}));
				}
				else
				{
					report = fixture.reviewer(job, review, next);
				}
				fixture.record(job, review, next, report);
				checkpoint?.("review-receipt", job);
				store.note("review-recorded", job.id, JSON.stringify({
					slot: next,
					plan: review.id,
					provider: executor ? "claude" : "fixture",
				}));
				break;
			}
			if (review.state === "complete")
			{
				store.save({
					...job,
					phase: "open",
					review: review.id,
				}, "review-passed", review.id);
				break;
			}
			if (executor && !worker)
			{
				throw new Error("Claude requested changes; this live profile uses a fixture implementer");
			}
			if (job.fixes >= maxFixes || review.state !== "changes-requested")
			{
				throw new Error("review has unresolved findings");
			}
			store.save({
				...job,
				phase: "implement",
				fixes: job.fixes + 1,
				findings: Object.values(review.reports).flatMap((report) => report.findings.filter((finding) => finding.severity === "real").map((finding) => finding.evidence)),
				verified: undefined,
				review: undefined,
			}, "fix-requested");
			break;
		}
		case "open":
		case "ci":
		case "land":
			landStep(fixture, store, job, checkpoint);
			break;
		case "retarget":
		{
			const head = fixture.mergeBase(job);
			store.save({
				...job,
				phase: "verify",
				head,
				base: job.retarget!,
				retarget: undefined,
				verified: undefined,
				review: undefined,
			}, "retargeted", head);
			break;
		}
	}
}

/** Drive one bounded batch. Only this process writes item state or mutates fixture Git refs. */
export async function drive(fixture: Fixture, store: Store, limits?: { limit: number;
	parallel: number;
	profile?: Profile }, checkpoint?: Checkpoint, executor?: ReviewExecutor, worker?: WorkExecutor): Promise<void>
{
	const profile = limits ? limits.profile ?? "fixture" : store.read()?.profile;
	if ((profile === "claude-review" || profile === "claude") !== Boolean(executor) || (profile === "claude") !== Boolean(worker))
	{
		throw new Error("review provider must match the run profile");
	}
	store.acquire(process.pid, limits);
	const running = new Map<string, Promise<void>>();
	const cancellation = new AbortController();
	try
	{
		for (;;)
		{
			const run = store.read()!;
			if (run.mode === "stopped")
			{
				cancellation.abort();
			}
			if (run.mode !== "running")
			{
				if (!running.size)
				{
					return;
				}
				await Promise.race([...running.values(), delay(50)]);
				continue;
			}
			if (admitOne(run, store, fixture))
			{
				continue;
			}
			for (const job of run.jobs)
			{
				if (settled(job) || running.has(job.id))
				{
					continue;
				}
				const operation = step(fixture, store, job, cancellation.signal, checkpoint, executor, worker)
					.catch((error: unknown) =>
					{
						if (!cancellation.signal.aborted)
						{
							const reason = error instanceof Error ? error.message.split("\n")[0] : String(error);
							store.save({
								...job,
								phase: "parked",
								reason,
							}, "parked", reason);
						}
					})
					.finally(() => running.delete(job.id));
				running.set(job.id, operation);
			}
			if (!running.size)
			{
				return;
			}
			await Promise.race([...running.values(), delay(50)]);
		}
	}
	finally
	{
		store.release(process.pid);
	}
}
