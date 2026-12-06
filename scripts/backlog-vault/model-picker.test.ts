/**
 * model-picker.ts (S314 ACs 2, 3, 6): task floors and clamping via `plan-review.py`'s `is_sensitive`
 * over Python stdin JSON, monotonic tier escalation (`nextTier`), matched-trial model selection
 * (`trialAlternative`), agent coverage, and CLI entry point.
 */

import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import {
	main, modelFloor, nextTier, PICK_TASK_KINDS, planReviewBridge, planReviewFlags, sensitiveFlags, TASK_AGENT_MAP, trialAlternative, UNPICKED_AGENTS,
} from "./model-picker.ts";

afterEach(() =>
{
	vi.restoreAllMocks();
});

// Timing (LOOP §7 checklist item 42, measured 2026-12-06 after per-(fn, path) memoization in planReviewFlags):
// full file 2.41 s alone (max test 1.21 s; modelFloor test 0.60 s), 2.83 s under parallel 4-file load
// (max test 1.34 s; modelFloor test 0.72 s), well inside vitest.config.ts's 30 s testTimeout.
describe("model-picker (S314 ACs 2, 3, 6)", () =>
{
	it("S314 AC 2: modelFloor assigns Opus floor for sensitive paths (via plan-review.py is_sensitive), backlog-reviewer, and db-reviewer, and Haiku floor for all other picked tasks", () =>
	{
		// Real Python stdin-JSON bridge to scripts/claude-review/plan-review.py is_sensitive.
		expect(sensitiveFlags([
			"web/src/App.tsx",
			".github/workflows/ci.yml",
			"functions/src/auth/login.ts",
			"web/src/session/store.ts",
			"functions/src/adapters/postgres/migrations/001.sql",
			"docs/v3/FEATURES.md",
		])).toEqual([false, true, true, true, true, false]);
		expect(sensitiveFlags([])).toEqual([]);

		// Opus-floor review kinds even with no sensitive paths.
		for (const kind of ["backlog-reviewer", "db-reviewer"] as const)
		{
			const r = modelFloor(kind, ["docs/v3/FEATURES.md"]);
			expect(r.floor).toBe("opus");
			expect(r.model).toBe("opus");
			expect(r.clamped).toBe(false);
			expect(r.sensitivePaths).toEqual([]);
		}
		// Opus-floor kind that also touches a sensitive path records both.
		const dbSens = modelFloor("db-reviewer", ["functions/src/adapters/postgres/migrations/001.sql"]);
		expect(dbSens.floor).toBe("opus");
		expect(dbSens.sensitivePaths).toEqual(["functions/src/adapters/postgres/migrations/001.sql"]);
		expect(dbSens.reason).toContain("sensitive");

		// Every other picked task has a Haiku floor on non-sensitive paths, and Opus floor on sensitive paths.
		const haikuFloorKinds = PICK_TASK_KINDS.filter((k) => k !== "backlog-reviewer" && k !== "db-reviewer");
		expect(haikuFloorKinds).toEqual([
			"story",
			"bug",
			"design-story",
			"fix-round",
			"fix-plan-reviewer",
			"pre-pr-reviewer",
			"doc-parity-reviewer",
			"design-intake-reviewer",
			"design-intake-merger",
		]);
		for (const kind of haikuFloorKinds)
		{
			const plain = modelFloor(kind, ["web/src/App.tsx"]);
			expect(plain.floor, kind).toBe("haiku");
			expect(plain.model, kind).toBe("haiku");
			expect(plain.clamped, kind).toBe(false);

			const sens = modelFloor(kind, ["web/src/App.tsx", "functions/src/auth/oauth.ts"]);
			expect(sens.floor, `${kind} sensitive`).toBe("opus");
			expect(sens.model, `${kind} sensitive`).toBe("opus");
			expect(sens.sensitivePaths, `${kind} sensitive`).toEqual(["functions/src/auth/oauth.ts"]);
		}

		// TASK_AGENT_MAP and UNPICKED_AGENTS are disjoint and cover the explicit set of known agents
		// (the live .claude/agents/*.md disk check lives in scripts/verify-S314.sh so @bt/backlog-vault#test
		// never reads undeclared files outside turbo.json).
		const pickedAgents = Object.values(TASK_AGENT_MAP);
		const unpickedSet = new Set<string>(UNPICKED_AGENTS);
		for (const agent of pickedAgents)
		{
			expect(unpickedSet.has(agent), `agent '${agent}' must not be in both TASK_AGENT_MAP and UNPICKED_AGENTS`).toBe(false);
		}
		expect([...new Set([...pickedAgents, ...UNPICKED_AGENTS])].sort()).toEqual([
			"arbiter",
			"backlog-reviewer",
			"bug-worker",
			"claude",
			"db-reviewer",
			"design-intake-merger",
			"design-intake-reviewer",
			"doc-parity-reviewer",
			"fix-plan-reviewer",
			"fix-worker",
			"model-picker",
			"pre-pr-reviewer",
			"review-tracker",
			"run-judge",
			"story-worker",
		]);
	});

	it("S314 AC 2: planReviewFlags memoizes per (fn, path) in-process, sends only deduplicated uncached paths, and isolates predicates", () =>
	{
		const spy = vi.spyOn(planReviewBridge, "run");

		// 1. First query on fresh uncached paths triggers exactly 1 Python invocation.
		expect(sensitiveFlags(["memo-a.ts", "functions/src/auth/memo-b.ts"])).toEqual([false, true]);
		expect(spy).toHaveBeenCalledTimes(1);
		expect(spy).toHaveBeenNthCalledWith(1, "is_sensitive", ["memo-a.ts", "functions/src/auth/memo-b.ts"]);

		// 2. 20 repeated calls on those cached paths trigger 0 additional Python invocations.
		for (let i = 0; i < 20; i++)
		{
			const r = modelFloor("story", ["memo-a.ts", "functions/src/auth/memo-b.ts"]);
			expect(r.floor).toBe("opus");
			expect(r.sensitivePaths).toEqual(["functions/src/auth/memo-b.ts"]);
		}
		expect(spy).toHaveBeenCalledTimes(1);

		// 3. Partial miss with duplicate uncached path triggers 1 invocation for only the deduplicated uncached path.
		expect(sensitiveFlags(["memo-a.ts", "memo-c.ts", "memo-c.ts"])).toEqual([false, false, false]);
		expect(spy).toHaveBeenCalledTimes(2);
		expect(spy).toHaveBeenNthCalledWith(2, "is_sensitive", ["memo-c.ts"]);

		// 4. Predicate isolation: web/package.json is not sensitive, but IS a reviewer path.
		expect(sensitiveFlags(["web/package.json"])).toEqual([false]);
		expect(spy).toHaveBeenCalledTimes(3);
		expect(planReviewFlags("is_reviewer_path", ["web/package.json"])).toEqual([true]);
		expect(spy).toHaveBeenCalledTimes(4);
		expect(spy).toHaveBeenNthCalledWith(4, "is_reviewer_path", ["web/package.json"]);
		// Both predicates remain cached independently.
		expect(sensitiveFlags(["web/package.json"])).toEqual([false]);
		expect(planReviewFlags("is_reviewer_path", ["web/package.json"])).toEqual([true]);
		expect(spy).toHaveBeenCalledTimes(4);
	});

	it("S314 AC 2: modelFloor clamps picks below the floor and leaves picks at or above the floor unchanged, and rejects unpicked agents", () =>
	{
		// Clamping picks below an Opus floor (sensitive path or Opus-floor review).
		const clampedHaiku = modelFloor("pre-pr-reviewer", [".claude/settings.json"], "haiku");
		expect(clampedHaiku).toMatchObject({
			floor: "opus",
			model: "opus",
			clamped: true,
			sensitivePaths: [".claude/settings.json"],
		});

		const clampedSonnet = modelFloor("backlog-reviewer", [], "sonnet");
		expect(clampedSonnet).toMatchObject({
			floor: "opus",
			model: "opus",
			clamped: true,
		});

		// Picks at or above the floor stay unclamped.
		expect(modelFloor("db-reviewer", [], "opus")).toMatchObject({
			floor: "opus",
			model: "opus",
			clamped: false,
		});
		for (const m of ["haiku", "sonnet", "opus"] as const)
		{
			expect(modelFloor("story", ["web/src/App.tsx"], m)).toMatchObject({
				floor: "haiku",
				model: m,
				clamped: false,
			});
		}

		// Unpicked agents and invalid inputs are rejected before applying floors.
		for (const unpicked of UNPICKED_AGENTS)
		{
			expect(() => modelFloor(unpicked, [])).toThrow(/keeps its own definition/);
		}
		expect(() => modelFloor("not-a-task", [])).toThrow(/unknown task kind/);
		expect(() => modelFloor("story", [], "gpt4")).toThrow(/unknown model/);
	});

	it("S314 AC 3: nextTier covers every monotonic escalation step including (opus, low) and (sonnet, high) and stops at (opus, high)", () =>
	{
		// Haiku (any effort) → Sonnet (keeping high, else medium)
		expect(nextTier({
			model: "haiku",
			effort: "low",
		})).toEqual({
			model: "sonnet",
			effort: "medium",
		});
		expect(nextTier({
			model: "haiku",
			effort: "medium",
		})).toEqual({
			model: "sonnet",
			effort: "medium",
		});
		expect(nextTier({
			model: "haiku",
			effort: "high",
		})).toEqual({
			model: "sonnet",
			effort: "high",
		});

		// Sonnet (any effort) → Opus (keeping high, else medium)
		expect(nextTier({
			model: "sonnet",
			effort: "low",
		})).toEqual({
			model: "opus",
			effort: "medium",
		});
		expect(nextTier({
			model: "sonnet",
			effort: "medium",
		})).toEqual({
			model: "opus",
			effort: "medium",
		});
		expect(nextTier({
			model: "sonnet",
			effort: "high",
		})).toEqual({
			model: "opus",
			effort: "high",
		});

		// Opus steps up effort: low → medium → high → null (top)
		expect(nextTier({
			model: "opus",
			effort: "low",
		})).toEqual({
			model: "opus",
			effort: "medium",
		});
		expect(nextTier({
			model: "opus",
			effort: "medium",
		})).toEqual({
			model: "opus",
			effort: "high",
		});
		expect(nextTier({
			model: "opus",
			effort: "high",
		})).toBeNull();

		// Invalid inputs rejected.
		expect(() => nextTier({
			model: "bad" as "haiku",
			effort: "low",
		})).toThrow(/unknown model/);
		expect(() => nextTier({
			model: "opus",
			effort: "max" as "high",
		})).toThrow(/unknown effort/);
	});

	it("S314 AC 6: trialAlternative picks another model at or above the floor for opus, haiku, and sonnet and skips Opus-floor tasks", () =>
	{
		// Opus floor: never eligible for a trial.
		expect(trialAlternative("opus", "opus")).toBeNull();
		expect(trialAlternative("sonnet", "opus")).toBeNull();
		expect(trialAlternative("haiku", "opus")).toBeNull();

		// Haiku floor: opus -> sonnet, haiku -> sonnet, sonnet -> opus|haiku at random.
		expect(trialAlternative("opus", "haiku")).toBe("sonnet");
		expect(trialAlternative("haiku", "haiku")).toBe("sonnet");
		expect(trialAlternative("sonnet", "haiku", () => 0.1)).toBe("opus");
		expect(trialAlternative("sonnet", "haiku", () => 0.9)).toBe("haiku");

		// Sonnet floor: sonnet (or unclamped haiku clamped to sonnet) can only move up to opus, never below floor to haiku.
		expect(trialAlternative("sonnet", "sonnet", () => 0.9)).toBe("opus");
		expect(trialAlternative("haiku", "sonnet")).toBe("opus");
		expect(trialAlternative("opus", "sonnet")).toBe("sonnet");

		// Malformed picked or floor is rejected before the Opus-floor exemption and fallback branches (LOOP §7 item 31).
		expect(() => trialAlternative("gpt4", "opus")).toThrow(/unknown model/);
		expect(() => trialAlternative("gpt4", "haiku")).toThrow(/unknown model/);
		expect(() => trialAlternative("haiku", "bad")).toThrow(/unknown model/);
		expect(() => trialAlternative("opus", "")).toThrow(/unknown model/);
	});

	it("CLI floor, next-tier, and trial subcommands print JSON and reject bad usage", () =>
	{
		const out: string[] = [];
		const err: string[] = [];
		vi.spyOn(console, "log").mockImplementation((...a: unknown[]) => out.push(a.join(" ")));
		vi.spyOn(console, "error").mockImplementation((...a: unknown[]) => err.push(a.join(" ")));

		expect(main(["floor", "--task", "story", "--path", "functions/src/auth/x.ts", "--model", "haiku"])).toBe(0);
		expect(JSON.parse(out.pop()!)).toMatchObject({
			floor: "opus",
			model: "opus",
			clamped: true,
		});

		expect(main(["next-tier", "--model", "opus", "--effort", "low"])).toBe(0);
		expect(JSON.parse(out.pop()!)).toEqual({
			model: "opus",
			effort: "medium",
		});

		expect(main(["trial", "--model", "haiku", "--floor", "haiku"])).toBe(0);
		expect(JSON.parse(out.pop()!)).toBe("sonnet");

		expect(main(["trial", "--model", "haiku", "--floor", "sonnet"])).toBe(0);
		expect(JSON.parse(out.pop()!)).toBe("opus");

		expect(main(["floor"])).toBe(2);
		expect(main(["next-tier", "--model", "opus"])).toBe(2);
		expect(main(["trial", "--model", "opus"])).toBe(2);
		expect(main(["unknown"])).toBe(2);
	});
});
