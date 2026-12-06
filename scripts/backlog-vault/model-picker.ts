/**
 * Model picker rules (S314 ACs 2, 3, 6): the one source of truth (ADR-025) for task model floors,
 * clamping a pick to its floor, monotonic tier escalation, matched-trial model selection, and the
 * Python stdin-JSON bridge to `scripts/claude-review/plan-review.py` (`is_sensitive` and
 * `is_reviewer_path`, never duplicating `plan-review.py`'s sensitive path lists in TypeScript).
 *
 * Floors (AC 2):
 * - Any picked task touching a sensitive path (`is_sensitive` in `plan-review.py`), and pre-PR
 *   reviewers of a sensitive diff: **Opus** floor.
 * - `backlog-reviewer` and `db-reviewer`: **Opus** floor.
 * - Every other picked task (`story`, `bug`, `design-story`, `fix-round`, `fix-plan-reviewer`,
 *   non-sensitive `pre-pr-reviewer`, `doc-parity-reviewer`, `design-intake-reviewer`,
 *   `design-intake-merger`): **Haiku** floor.
 * - Unpicked agents (`review-tracker`, `run-judge`, `arbiter`, `model-picker`) keep their own
 *   definitions' models and are rejected by {@link modelFloor}.
 *
 * Escalation (AC 3, {@link nextTier}): monotonic in both model and effort:
 * - `(haiku, low|medium) → (sonnet, medium)`, `(haiku, high) → (sonnet, high)`
 * - `(sonnet, low|medium) → (opus, medium)`, `(sonnet, high) → (opus, high)`
 * - `(opus, low) → (opus, medium)`, `(opus, medium) → (opus, high)`, `(opus, high) → null` (top)
 *
 * CLI (from the repository root):
 *   node scripts/backlog-vault/model-picker.ts floor --task <kind> [--path <p>…] [--model <m>]
 *   node scripts/backlog-vault/model-picker.ts next-tier --model <m> --effort <e>
 *   node scripts/backlog-vault/model-picker.ts trial --model <m> --floor <f>
 */

import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { isRunDirectly } from "./run-directly.ts";

/** Models the picker may choose, ordered from weakest to strongest. */
export const PICK_MODELS = ["haiku", "sonnet", "opus"] as const;
export type PickModel = typeof PICK_MODELS[number];

/** Effort levels the picker may choose, ordered from lowest to highest. */
export const PICK_EFFORTS = ["low", "medium", "high"] as const;
export type PickEffort = typeof PICK_EFFORTS[number];

/**
 * Item-scoped build task kinds (S314 AC 4): findings, fix rounds, and `turn-cap` hits on an item
 * are attributed only to the newest build pick on that item at or before the event, never to a
 * reviewer or fix-round pick on the same item.
 */
export const BUILD_TASK_KINDS = ["story", "bug", "design-story"] as const;
export type BuildTaskKind = typeof BUILD_TASK_KINDS[number];

/** Every task kind routed through `model-picker` (S314 ACs 1, 2, 4). */
export const PICK_TASK_KINDS = [
	"story",
	"bug",
	"design-story",
	"fix-round",
	"fix-plan-reviewer",
	"pre-pr-reviewer",
	"backlog-reviewer",
	"db-reviewer",
	"doc-parity-reviewer",
	"design-intake-reviewer",
	"design-intake-merger",
] as const;
export type PickTaskKind = typeof PICK_TASK_KINDS[number];

/**
 * Agents kept on their own definitions' models and never picked by `model-picker` (S314 AC 2):
 * trackers, the run judge, the fix-loop arbiter, and the picker itself.
 */
export const UNPICKED_AGENTS = ["review-tracker", "run-judge", "arbiter", "model-picker"] as const;
export type UnpickedAgent = typeof UNPICKED_AGENTS[number];

/**
 * Maps each picked task kind to the subagent type that runs it (S314 ACs 2 & 5).
 * Design stories use the plain `claude` agent (with Figma MCP tools) while no `design-worker` exists.
 */
export const TASK_AGENT_MAP: Record<PickTaskKind, string> = {
	"story": "story-worker",
	"bug": "bug-worker",
	"design-story": "claude",
	"fix-round": "fix-worker",
	"fix-plan-reviewer": "fix-plan-reviewer",
	"pre-pr-reviewer": "pre-pr-reviewer",
	"backlog-reviewer": "backlog-reviewer",
	"db-reviewer": "db-reviewer",
	"doc-parity-reviewer": "doc-parity-reviewer",
	"design-intake-reviewer": "design-intake-reviewer",
	"design-intake-merger": "design-intake-merger",
};

/** Task kinds that always have an Opus floor regardless of paths (S314 AC 2). */
const OPUS_FLOOR_TASKS: readonly PickTaskKind[] = ["backlog-reviewer", "db-reviewer"];

/** Numeric rank for model comparison (higher is stronger). */
const MODEL_RANK: Record<PickModel, number> = {
	haiku: 0,
	sonnet: 1,
	opus: 2,
};

/** One `(model, effort)` tier in the escalation ladder. */
export interface ModelTier
{
	model: PickModel;
	effort: PickEffort;
}

/** Result of {@link modelFloor}: the task's floor, why it applies, and the clamped model when a pick was given. */
export interface FloorResult
{
	floor: PickModel;
	reason: string;
	sensitivePaths: string[];
	/** Effective model after clamping `picked` (or `floor` when no `picked` was passed). */
	model: PickModel;
	/** True when `picked` was below `floor` and raised to `floor`. */
	clamped: boolean;
}

const PLAN_REVIEW = join(dirname(fileURLToPath(import.meta.url)), "../claude-review/plan-review.py");

/** In-process cache for {@link planReviewFlags}, keyed by `<fn>\0<path>`. */
const planReviewFlagCache = new Map<string, boolean>();

/** Run one Python stdin-JSON batch against `scripts/claude-review/plan-review.py` for uncached paths. */
function runPlanReviewPython(fn: "is_reviewer_path" | "is_sensitive", paths: readonly string[]): boolean[]
{
	const code = [
		"import importlib.util, json, sys",
		"spec = importlib.util.spec_from_file_location('plan_review', sys.argv[1])",
		"mod = importlib.util.module_from_spec(spec)",
		"spec.loader.exec_module(mod)",
		`fn = getattr(mod, ${JSON.stringify(fn)})`,
		"print(json.dumps([bool(fn(p)) for p in json.load(sys.stdin)]))",
	].join("\n");
	const run = spawnSync("python3", ["-c", code, PLAN_REVIEW], {
		encoding: "utf8",
		input: JSON.stringify(paths),
		env: {
			PATH: process.env["PATH"] ?? "/usr/bin:/bin",
			PYTHONDONTWRITEBYTECODE: "1",
		},
	});
	if (run.status !== 0)
	{
		throw new Error(`${fn} failed: ${run.stderr || run.error?.message}`);
	}
	return JSON.parse(run.stdout) as boolean[];
}

/**
 * Spyable wrapper around the Python stdin-JSON bridge (`scripts/claude-review/plan-review.py`),
 * invoked by {@link planReviewFlags} only for deduplicated uncached paths.
 */
export const planReviewBridge = {
	run: runPlanReviewPython,
};

/**
 * Call one boolean predicate (`is_reviewer_path` or `is_sensitive`) in `scripts/claude-review/plan-review.py`
 * for each path in order, memoized per `(fn, path)` in-process and querying only deduplicated uncached paths
 * in a single `python3` invocation over stdin JSON (ADR-025: its path lists are never copied into TypeScript).
 * Uses a clean environment with `PYTHONDONTWRITEBYTECODE=1` so importing the module never rewrites `__pycache__`,
 * and passes paths on stdin rather than argv to avoid `MAX_ARG_STRLEN` (E2BIG, #886).
 */
export function planReviewFlags(fn: "is_reviewer_path" | "is_sensitive", paths: readonly string[]): boolean[]
{
	if (paths.length === 0)
	{
		return [];
	}
	const missing: string[] = [];
	const seenMissing = new Set<string>();
	for (const p of paths)
	{
		const key = `${fn}\0${p}`;
		if (!planReviewFlagCache.has(key) && !seenMissing.has(p))
		{
			seenMissing.add(p);
			missing.push(p);
		}
	}
	if (missing.length > 0)
	{
		const flags = planReviewBridge.run(fn, missing);
		for (let i = 0; i < missing.length; i++)
		{
			planReviewFlagCache.set(`${fn}\0${missing[i]!}`, flags[i] === true);
		}
	}
	return paths.map((p) => planReviewFlagCache.get(`${fn}\0${p}`) === true);
}

/**
 * `plan-review.py`'s `is_sensitive` for each path, in order, via one Python stdin-JSON call (S314 AC 2, ADR-025).
 * Never duplicates `plan-review.py`'s sensitive path prefixes or words in TypeScript.
 */
export function sensitiveFlags(paths: readonly string[]): boolean[]
{
	return planReviewFlags("is_sensitive", paths);
}

/** Validate a task kind before applying floor rules (LOOP §7 checklist item 31). */
function assertPickTaskKind(kind: string): PickTaskKind
{
	if ((UNPICKED_AGENTS as readonly string[]).includes(kind))
	{
		throw new Error(`'${kind}' keeps its own definition's model and is not routed through model-picker`);
	}
	if (!(PICK_TASK_KINDS as readonly string[]).includes(kind))
	{
		throw new Error(`unknown task kind '${kind}' (expected one of: ${PICK_TASK_KINDS.join(", ")})`);
	}
	return kind as PickTaskKind;
}

/** Validate a model name (`haiku`, `sonnet`, or `opus`). */
function assertPickModel(model: string): PickModel
{
	if (!(PICK_MODELS as readonly string[]).includes(model))
	{
		throw new Error(`unknown model '${model}' (expected ${PICK_MODELS.join("|")})`);
	}
	return model as PickModel;
}

/** Validate an effort level (`low`, `medium`, or `high`). */
function assertPickEffort(effort: string): PickEffort
{
	if (!(PICK_EFFORTS as readonly string[]).includes(effort))
	{
		throw new Error(`unknown effort '${effort}' (expected ${PICK_EFFORTS.join("|")})`);
	}
	return effort as PickEffort;
}

/**
 * Return a picked task's model floor from its `kind` and `paths`, and optionally clamp a picker's `picked`
 * model to that floor (S314 AC 2).
 *
 * Reads path sensitivity from `is_sensitive` in `scripts/claude-review/plan-review.py` via {@link sensitiveFlags}.
 * - `backlog-reviewer` and `db-reviewer`: Opus floor.
 * - Any picked task touching a sensitive path (including `pre-pr-reviewer` on a sensitive diff): Opus floor.
 * - Every other picked task: Haiku floor.
 *
 * When `picked` is given and below `floor`, `model` is raised to `floor` and `clamped` is `true`.
 * When `picked` is omitted, `model` equals `floor` and `clamped` is `false`.
 */
export function modelFloor(kind: string, paths: readonly string[], picked?: string): FloorResult
{
	const validKind = assertPickTaskKind(kind);
	const validPicked = picked === undefined ? undefined : assertPickModel(picked);
	const flags = sensitiveFlags(paths);
	const sensitivePaths = paths.filter((_, i) => flags[i] === true);

	let floor: PickModel = "haiku";
	let reason = "default Haiku floor";
	if (OPUS_FLOOR_TASKS.includes(validKind))
	{
		floor = "opus";
		reason = sensitivePaths.length > 0
			? `${validKind} always has an Opus floor (and touches sensitive path: ${sensitivePaths[0]})`
			: `${validKind} always has an Opus floor`;
	}
	else if (sensitivePaths.length > 0)
	{
		floor = "opus";
		reason = `touches sensitive path (${sensitivePaths[0]})`;
	}

	if (validPicked === undefined)
	{
		return {
			floor,
			reason,
			sensitivePaths,
			model: floor,
			clamped: false,
		};
	}
	const clamped = MODEL_RANK[validPicked] < MODEL_RANK[floor];
	return {
		floor,
		reason,
		sensitivePaths,
		model: clamped ? floor : validPicked,
		clamped,
	};
}

/**
 * Return the next monotonic escalation tier above `current`, or `null` at the top `(opus, high)` (S314 AC 3):
 * - Haiku (any effort) → Sonnet (keeping `high`, else `medium`)
 * - Sonnet (any effort) → Opus (keeping `high`, else `medium`)
 * - Opus at `low` → Opus at `medium`
 * - Opus at `medium` → Opus at `high`
 * - Opus at `high` → `null` (no higher tier)
 *
 * Neither model nor effort ever moves down.
 */
export function nextTier(current: ModelTier): ModelTier | null
{
	const model = assertPickModel(current.model);
	const effort = assertPickEffort(current.effort);
	if (model === "haiku")
	{
		return {
			model: "sonnet",
			effort: effort === "high" ? "high" : "medium",
		};
	}
	if (model === "sonnet")
	{
		return {
			model: "opus",
			effort: effort === "high" ? "high" : "medium",
		};
	}
	if (effort === "low")
	{
		return {
			model: "opus",
			effort: "medium",
		};
	}
	if (effort === "medium")
	{
		return {
			model: "opus",
			effort: "high",
		};
	}
	return null;
}

/**
 * Choose the matched-trial alternative model for a pick on a task whose floor is below Opus (S314 AC 6):
 * - Validates both `picked` and `floor` first (LOOP §7 item 31), then clamps `picked` to `floor` before
 *   selecting an alternative so an unclamped pick below floor (e.g. `("haiku", "sonnet")`) never returns the
 *   clamped model itself.
 * - Floor `opus`: `null` (trials run only on items with a floor below Opus).
 * - Effective `opus` → `sonnet`.
 * - Effective `haiku` → `sonnet`.
 * - Effective `sonnet` → `opus` or `haiku` at random (via `rng`), never below `floor` (so `opus` when `floor === "sonnet"`).
 */
export function trialAlternative(picked: string, floor: string, rng: () => number = Math.random): PickModel | null
{
	const validPicked = assertPickModel(picked);
	const validFloor = assertPickModel(floor);
	if (validFloor === "opus")
	{
		return null;
	}
	const effectivePicked: PickModel = MODEL_RANK[validPicked] < MODEL_RANK[validFloor] ? validFloor : validPicked;
	const candidates: PickModel[] = effectivePicked === "sonnet"
		? (["opus", "haiku"] as PickModel[]).filter((m) => MODEL_RANK[m] >= MODEL_RANK[validFloor])
		: ["sonnet"];
	if (candidates.length === 1)
	{
		return candidates[0]!;
	}
	return candidates[rng() < 0.5 ? 0 : 1]!;
}

/** CLI entry point for floor, next-tier, and trial helpers. */
export function main(argv: string[]): number
{
	const { values, positionals } = parseArgs({
		args: argv,
		allowPositionals: true,
		options: {
			task: {
				type: "string",
			},
			path: {
				type: "string",
				multiple: true,
			},
			model: {
				type: "string",
			},
			effort: {
				type: "string",
			},
			floor: {
				type: "string",
			},
		},
	});
	switch (positionals[0])
	{
		case "floor":
			if (!values.task)
			{
				console.error("usage: model-picker.ts floor --task <kind> [--path <p>…] [--model <m>]");
				return 2;
			}
			console.log(JSON.stringify(modelFloor(values.task, values.path ?? [], values.model), null, "\t"));
			return 0;
		case "next-tier":
			if (!values.model || !values.effort)
			{
				console.error("usage: model-picker.ts next-tier --model <m> --effort <e>");
				return 2;
			}
			console.log(JSON.stringify(nextTier({
				model: values.model as PickModel,
				effort: values.effort as PickEffort,
			})));
			return 0;
		case "trial":
			if (!values.model || !values.floor)
			{
				console.error("usage: model-picker.ts trial --model <m> --floor <f>");
				return 2;
			}
			console.log(JSON.stringify(trialAlternative(values.model, values.floor)));
			return 0;
		default:
			console.error("usage: model-picker.ts floor|next-tier|trial …");
			return 2;
	}
}

if (isRunDirectly(import.meta.url))
{
	try
	{
		process.exitCode = main(process.argv.slice(2));
	}
	catch (e)
	{
		console.error(`model-picker.ts: ${(e as Error).message}`);
		process.exitCode = 2;
	}
}
