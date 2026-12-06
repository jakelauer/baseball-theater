#!/usr/bin/env bash
# Grader for story S314 — model-picker agent, task floors and clamping (via plan-review.py is_sensitive),
# monotonic escalation tiers, model-pick journal event and cross-run history, matched trials, and
# rule/skill/agent updates. A commit-time proof of this story (S84).
# Contract: frame note 00, "Verify-script contract" (docs/v3/backlog/frame/). No network: every test
# runs offline against fixtures or temp dirs. No writes outside /tmp. Does its own checking (never
# `pnpm verify`, which `scripts/audit.sh story` runs and records for AC 7); runs only S314's Vitest
# files below, by path.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: .claude/agents/model-picker.md parses as valid YAML (model: haiku, read-only tools) and names every brief field and the reply's three parts"
check 2 "AC 2: exported modelFloor uses plan-review.py is_sensitive over Python stdin JSON (no duplicated lists), covers all floors and clamping, and SKILL.md / LOOP.md / CLAUDE.md / pre-pr-reviewer.md point to the picker with Effort trial and fixed Sonnet/Opus sizing retired"
check 3 "AC 3: exported nextTier covers every monotonic escalation step (including (opus, low) and (sonnet, high)) and the top (opus, high); run-backlog SKILL states escalation triggers and never moving down"
check 4 "AC 4: claims.ts run event model-pick logs with optional ID and flags, stays out of runItemStates / runCapRefusal / summarizeRun setAside, runs.ts modelHistory reads open + ended journals deduplicated by id with build-pick attribution, and runs.ts evidence accepts --run-dir and includes it"
check 5 "AC 5: design stories name design-worker with Sonnet starting choice if merged, else plain claude agent with a picked model"
check 6 "AC 6: run-backlog SKILL states 1-in-10 matched trials (opus->sonnet, haiku->sonnet, sonnet->opus|haiku never below floor) logged with --trial and reported apart in history (named tests pass)"
check 7 "AC 8 and the fence: only files inside S314's scope fence and scripts/verify-S314.sh changed; no other grader changed; S314's snapshot records done"

# The stage commit S314 is cut from.
BASE=99d0e3b1c9a7aa49e6e94e435a356bdb101cfc50

TMP="$(mktemp -d /tmp/verify-S314.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
VAULT=scripts/backlog-vault

story_own_changed_files S314 "$BASE" . >"$TMP/changed"

# Grader's own rule (LOOP §7 checklist item 38): never pipe into grep -q under pipefail.
self_pipe="$(grep -nE '[|][[:space:]]*grep[[:space:]]+(-[a-zA-Z]*q|--quiet)' "$0" || true)"
[ -z "$self_pipe" ] || bad 7 "scripts/verify-S314.sh pipes into grep -q: $self_pipe"

# --- Run S314's own Vitest files once, filtered to S314 ACs ---
TESTS=(./model-picker.test.ts ./claims.test.ts ./run-limits.test.ts ./runs.test.ts)
have=()
for t in "${TESTS[@]}"; do [ -f "$VAULT/$t" ] && have+=("$t"); done
if [ "${#have[@]}" -gt 0 ]; then
	(cd "$VAULT" && GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 pnpm exec vitest run "${have[@]}" -t "S314 AC" --reporter=json --outputFile="$TMP/vault.json" >"$TMP/vault.log" 2>&1) ||
		echo "note: a test failed or did not run (see each check)"
fi
[ -f "$TMP/vault.json" ] && node -e '
	const r = require(process.argv[1]);
	for (const a of r.testResults.flatMap((t) => t.assertionResults)) console.log(`${a.status}\t${a.fullName.replace(/\n/g, " ")}`);
' "$TMP/vault.json" >"$TMP/results.tsv"

# want_passed <check> <file> <title> — the test is written in <file> under that title, ran, and passed.
want_passed() {
	local id="$1" file="$2" title="$3" status
	if ! { [ -f "$VAULT/$file" ] && has_match -F -- "$title" <"$VAULT/$file"; }; then
		bad "$id" "$VAULT/$file has no test named '$title'"
		return
	fi
	[ -f "$TMP/results.tsv" ] || { bad "$id" "the tests did not run; '$title' not proven"; return; }
	status="$(awk -F'\t' -v t="$title" 'index($2, t) { print $1; exit }' "$TMP/results.tsv")"
	case "$status" in
		passed) ;;
		"") bad "$id" "'$title' did not run" ;;
		*) bad "$id" "'$title' $status" ;;
	esac
}

# --- Check 1: AC 1: Picker agent ---
PICKER=.claude/agents/model-picker.md
if [ ! -f "$PICKER" ]; then
	bad 1 "missing $PICKER"
else
	if ! fm_err="$(node --input-type=module -e '
		import fs from "node:fs";
		import { parse } from "yaml";
		const text = fs.readFileSync(process.argv[1], "utf8");
		const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n/.exec(text);
		if (!m) { console.log("no frontmatter"); process.exit(0); }
		let fm;
		try { fm = parse(m[1]); }
		catch (e) { console.log(e instanceof Error ? e.message : String(e)); process.exit(0); }
		if (!fm || typeof fm !== "object" || Array.isArray(fm)) {
			console.log("frontmatter is not a YAML mapping");
			process.exit(0);
		}
		if (fm.name !== "model-picker") console.log(`name is ${fm.name}, expected model-picker`);
		if (fm.model !== "haiku") console.log(`model is ${fm.model}, expected haiku`);
		if (typeof fm.description !== "string" || !fm.description.trim()) console.log("missing description");
		const rawTools = Array.isArray(fm.tools)
			? fm.tools.map((t) => String(t).trim())
			: typeof fm.tools === "string"
				? fm.tools.split(",").map((t) => t.trim()).filter(Boolean)
				: [];
		if (rawTools.length === 0) console.log("missing tools list");
		const allowed = new Set(["Read", "Grep", "Glob"]);
		const badTools = rawTools.filter((t) => !allowed.has(t));
		if (badTools.length > 0) console.log(`non-read-only tools present: ${badTools.join(", ")}`);
	' "$PICKER")"; then
		bad 1 "$PICKER frontmatter: yaml parser failed"
	elif [ -n "$fm_err" ]; then
		bad 1 "$PICKER frontmatter: $(tr '\n' '; ' <<<"$fm_err")"
	fi

	# Strip YAML frontmatter before body checks so frontmatter keys never satisfy body assertions.
	node --input-type=module -e '
		import fs from "node:fs";
		const text = fs.readFileSync(process.argv[1], "utf8");
		const body = text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, "");
		fs.writeFileSync(process.argv[2], body, "utf8");
	' "$PICKER" "$TMP/picker-body.md"

	# Body brief fields and reply parts
	has_match -iF 'scope files' <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name scope files in the brief"
	has_match -F 'is_sensitive' <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name is_sensitive in the brief"
	has_match -F 'plan-review.py' <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name plan-review.py in the brief"
	has_match -iE 'diff.*size|story.*size|size.*(diff|story)' <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name diff or story size in the brief"
	has_match -iF 'barrier' <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name barrier in the brief"
	has_match -iF 'design' <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name design work in the brief"
	has_match -iF 'floor' <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name the floor in the brief"
	has_match -iF 'history' <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name history in the brief"
	for kind in story bug "fix round" "pre-PR" "design story" review merger; do
		has_match -iF "$kind" <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name task kind '$kind'"
	done
	for m in haiku sonnet opus low medium high; do
		has_match -F "$m" <"$TMP/picker-body.md" || bad 1 "$PICKER body does not name reply value '$m'"
	done
	has_match -iE 'one[- ]sentence reason' <"$TMP/picker-body.md" || bad 1 "$PICKER body does not ask for a one-sentence reason"
fi

# --- Check 2: AC 2: Floors, clamping, and rule/doc updates ---
MP="$VAULT/model-picker.ts"
if [ ! -f "$MP" ]; then
	bad 2 "missing $MP"
else
	has_match -E '^export function modelFloor\(' <"$MP" || bad 2 "$MP does not export modelFloor"
	has_match -F 'is_sensitive' <"$MP" || bad 2 "$MP does not invoke is_sensitive"
	has_match -F 'plan-review.py' <"$MP" || bad 2 "$MP does not call plan-review.py"
	has_match -F 'python3' <"$MP" || bad 2 "$MP does not invoke python3 over stdin JSON"
	if has_match -E 'SENSITIVE_PREFIXES|SENSITIVE_WORDS' <"$MP"; then
		bad 2 "$MP duplicates SENSITIVE_PREFIXES or SENSITIVE_WORDS in TypeScript (ADR-025)"
	fi
fi
want_passed 2 model-picker.test.ts "S314 AC 2: modelFloor assigns Opus floor for sensitive paths (via plan-review.py is_sensitive), backlog-reviewer, and db-reviewer, and Haiku floor for all other picked tasks"
want_passed 2 model-picker.test.ts "S314 AC 2: planReviewFlags memoizes per (fn, path) in-process, sends only deduplicated uncached paths, and isolates predicates"
want_passed 2 model-picker.test.ts "S314 AC 2: modelFloor clamps picks below the floor and leaves picks at or above the floor unchanged, and rejects unpicked agents"

# Every .claude/agents/*.md on disk is accounted for in TASK_AGENT_MAP or UNPICKED_AGENTS (checked here rather
# than in @bt/backlog-vault#test so Vitest does not read undeclared files outside turbo.json).
if [ -f "$MP" ]; then
	if ! agent_err="$(node --input-type=module -e '
		import fs from "node:fs";
		import { TASK_AGENT_MAP, UNPICKED_AGENTS } from "./scripts/backlog-vault/model-picker.ts";
		const disk = fs.readdirSync(".claude/agents").filter((f) => f.endsWith(".md")).map((f) => f.slice(0, -3)).sort();
		const covered = new Set([...Object.values(TASK_AGENT_MAP), ...UNPICKED_AGENTS]);
		const missing = disk.filter((a) => !covered.has(a));
		if (missing.length > 0) console.log(`uncovered .claude/agents/*.md: ${missing.join(", ")}`);
	')"; then
		bad 2 "failed to check .claude/agents/*.md coverage against $MP"
	elif [ -n "$agent_err" ]; then
		bad 2 "$agent_err"
	fi
fi

SKILL=.claude/skills/run-backlog/SKILL.md
if [ -f "$SKILL" ]; then
	# Extract the **Model picker section (structural end: next bold header or ## heading) for scoped checks.
	awk '/^\*\*Model picker/ { in_sec=1; print; next } in_sec && /^(\*\*|##)/ { exit } in_sec { print }' "$SKILL" >"$TMP/skill-picker.md"
	if [ ! -s "$TMP/skill-picker.md" ]; then
		bad 2 "$SKILL is missing the **Model picker** section"
	else
		has_match -F 'model-picker' <"$TMP/skill-picker.md" || bad 2 "$SKILL **Model picker** section does not name model-picker"
		has_match -iE 'Agent tool.*model.*effort|model.*and.*effort.*Agent tool' <"$TMP/skill-picker.md" || bad 2 "$SKILL **Model picker** section does not instruct passing model and effort to the Agent tool"
		has_match -F -- '--model' <"$TMP/skill-picker.md" || bad 2 "$SKILL **Model picker** section omits --model for clamping"
		for task in story bug design-story fix-round; do
			has_match -F "\`$task\`" <"$TMP/skill-picker.md" || bad 2 "$SKILL **Model picker** section does not name --task kind '$task'"
		done
		for agent in story-worker bug-worker fix-worker fix-plan-reviewer pre-pr-reviewer backlog-reviewer db-reviewer doc-parity-reviewer design-intake-reviewer design-intake-merger review-tracker run-judge arbiter; do
			has_match -F "$agent" <"$TMP/skill-picker.md" || bad 2 "$SKILL **Model picker** section does not name $agent"
		done
		has_match -iE 'review-tracker.*run-judge.*arbiter.*model-picker.*never picked' <"$TMP/skill-picker.md" || bad 2 "$SKILL **Model picker** section does not state unpicked agents keep their models and are never picked"
	fi
	# Retired-text negative checks stay on the full SKILL.md so superseded sizing cannot hide anywhere.
	if has_match -F 'Effort trial, the next run only' <"$SKILL"; then
		bad 2 "$SKILL still contains the retired 'Effort trial, the next run only' paragraph"
	fi
	if has_match -F 'one fresh-context `pre-pr-reviewer` on Sonnet' <"$SKILL"; then
		bad 2 "$SKILL still has superseded fixed Sonnet sizing for small pre-PR reviews"
	fi
	if has_match -F 'on Opus when a sensitive path is touched and on Sonnet otherwise' <"$SKILL"; then
		bad 2 "$SKILL still has superseded fixed Opus/Sonnet sizing for big/sensitive pre-PR reviews"
	fi
else
	bad 2 "missing $SKILL"
fi

if [ -f docs/v3/LOOP.md ]; then
	has_match -F 'model-picker' <docs/v3/LOOP.md || bad 2 "docs/v3/LOOP.md does not point to model-picker"
	if has_match -F 'one `pre-pr-reviewer` on Sonnet covering all four slices' <docs/v3/LOOP.md; then
		bad 2 "docs/v3/LOOP.md §7 still has superseded fixed Sonnet sizing"
	fi
	if has_match -F 'on Opus when the diff touches a sensitive path, else Sonnet' <docs/v3/LOOP.md; then
		bad 2 "docs/v3/LOOP.md §7 still has superseded fixed Opus/Sonnet sizing"
	fi
	if has_match -F '(Sonnet, or Opus for a sensitive path, as in step 2)' <docs/v3/LOOP.md; then
		bad 2 "docs/v3/LOOP.md §7 step 3.2 still has superseded fixed Sonnet/Opus sizing"
	fi
else
	bad 2 "missing docs/v3/LOOP.md"
fi

if [ -f CLAUDE.md ]; then
	has_match -F 'model-picker' <CLAUDE.md || bad 2 "CLAUDE.md does not point to model-picker"
else
	bad 2 "missing CLAUDE.md"
fi

PRR=.claude/agents/pre-pr-reviewer.md
if [ -f "$PRR" ]; then
	if ! prr_err="$(node --input-type=module -e '
		import fs from "node:fs";
		import { parse } from "yaml";
		const text = fs.readFileSync(process.argv[1], "utf8");
		const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n/.exec(text);
		if (!m) { console.log("no frontmatter"); process.exit(0); }
		let fm;
		try { fm = parse(m[1]); }
		catch (e) { console.log(e instanceof Error ? e.message : String(e)); process.exit(0); }
		if (!fm || typeof fm !== "object" || Array.isArray(fm)) { console.log("not a mapping"); process.exit(0); }
		if (fm.name !== "pre-pr-reviewer") console.log(`name is ${fm.name}`);
		if (typeof fm.description !== "string" || !fm.description.includes("model-picker")) console.log("description does not point to model-picker");
		if (typeof fm.description === "string" && fm.description.includes("pass `model: \"opus\"` only when")) console.log("description still has superseded fixed Sonnet/Opus rule");
		if (typeof fm.description === "string" && !(/non-sensitive.*when no picker runs/i.test(fm.description) && /sensitive.*require Opus/i.test(fm.description))) {
			console.log("description must scope model: sonnet fallback to non-sensitive diffs and keep Opus for sensitive diffs");
		}
	' "$PRR")"; then
		bad 2 "$PRR frontmatter: yaml parser failed"
	elif [ -n "$prr_err" ]; then
		bad 2 "$PRR frontmatter: $(tr '\n' '; ' <<<"$prr_err")"
	fi
else
	bad 2 "missing $PRR"
fi

# --- Check 3: AC 3: Moving up a tier ---
if [ -f "$MP" ]; then
	has_match -E '^export function nextTier\(' <"$MP" || bad 3 "$MP does not export nextTier"
fi
if [ -f "$VAULT/runs.ts" ]; then
	has_match -E '^export const MODEL_ESCALATE_FAILURES\b' <"$VAULT/runs.ts" || bad 3 "$VAULT/runs.ts does not export MODEL_ESCALATE_FAILURES"
fi
want_passed 3 model-picker.test.ts "S314 AC 3: nextTier covers every monotonic escalation step including (opus, low) and (sonnet, high) and stops at (opus, high)"
if [ -f "$SKILL" ]; then
	has_match -F 'nextTier' <"$SKILL" || bad 3 "$SKILL does not name nextTier"
	has_match -iE 'never moves? down' <"$SKILL" || bad 3 "$SKILL does not state a task never moves down within an item"
	has_match -F 'MODEL_ESCALATE_FAILURES' <"$SKILL" || bad 3 "$SKILL does not name MODEL_ESCALATE_FAILURES"
	has_match -iE '\(opus, high\).*arbiter|arbiter.*\(opus, high\)' <"$SKILL" || bad 3 "$SKILL does not state (opus, high) precedence between nextTier escalation and arbiter exit"
fi

# --- Check 4: AC 4: Logging, non-interference, history, evidence ---
if [ -f "$VAULT/runs.ts" ]; then
	has_match -E '^export function modelHistory\(' <"$VAULT/runs.ts" || bad 4 "$VAULT/runs.ts does not export modelHistory"
fi
want_passed 4 claims.test.ts "S314 AC 4: model-pick logs with optional ID and --task/--model/--effort/--reason/--clamped/--escalated/--trial and rejects bad input"
want_passed 4 claims.test.ts "S314 AC 4: model-pick does not bypass runCapRefusal when logged before item-start"
want_passed 4 run-limits.test.ts "S314 AC 4: model-pick is ignored by runItemStates and runResolved so planned and terminal states stay true"
want_passed 4 runs.test.ts "S314 AC 4: modelHistory builds across open and ended journals deduplicated by id, ignores runs/between and pre-S314 journals, and attributes defects to newest build pick only"
want_passed 4 runs.test.ts "S314 AC 4: model-pick does not affect summarizeRun setAside or runProgress, and runs.ts evidence accepts --run-dir and includes modelHistory"
want_passed 4 runs.test.ts "S314 AC 4: modelHistoryFromJournals ignores pre-pick findings, separates multi-build-pick attributions, and guards empty IDs"
want_passed 4 runs.test.ts "S314 AC 4: modelHistoryFromJournals and prePrFindingsByPr skip non-object entries in j.events without throwing"
want_passed 4 runs.test.ts "S314 AC 4: modelHistory prefers extraJournals over open journal over stale ended copy for the same run id"

# --- Check 5: AC 5: Design worker starting choice or plain claude agent ---
if [ -f "$SKILL" ]; then
	awk '/^\*\*A design story/ { in_sec=1; print; next } in_sec && /^$/ { exit } in_sec { print }' "$SKILL" >"$TMP/skill-design.md"
fi
if [ -f .claude/agents/design-worker.md ]; then
	[ -s "$TMP/skill-design.md" ] && has_match -F 'design-worker' <"$TMP/skill-design.md" && has_match -F 'model-picker' <"$TMP/skill-design.md" || bad 5 "$SKILL **A design story** paragraph does not pair design-worker with model-picker"
	[ -s "$TMP/picker-body.md" ] && has_match -iE 'design-worker.*(sonnet|usual (first|starting) pick)|(sonnet|usual (first|starting) pick).*design-worker' <"$TMP/picker-body.md" || bad 5 "$PICKER body does not pair design-worker with Sonnet / usual first pick"
	if [ -s "$TMP/picker-body.md" ] && has_match -iE 'no `?design-worker`?|plain `?claude`? agent' <"$TMP/picker-body.md"; then
		bad 5 "$PICKER body still carries fallback wording (no design-worker / plain claude agent) after design-worker.md exists"
	fi
else
	[ -s "$TMP/skill-design.md" ] && has_match -F 'subagent_type: "claude"' <"$TMP/skill-design.md" && has_match -F 'model-picker' <"$TMP/skill-design.md" || bad 5 "$SKILL **A design story** paragraph does not pair subagent_type: \"claude\" with model-picker"
	[ -s "$TMP/picker-body.md" ] && has_match -iE 'plain.*claude|claude.*agent' <"$TMP/picker-body.md" || bad 5 "$PICKER body does not name plain claude agent for design stories"
	[ -s "$TMP/picker-body.md" ] && has_match -iE 'design story.*sonnet|sonnet.*design story' <"$TMP/picker-body.md" || bad 5 "$PICKER body does not name Sonnet as usual first pick for a design story"
fi

# --- Check 6: AC 6: Matched trials ---
if [ -f "$VAULT/runs.ts" ]; then
	has_match -E '^export const MODEL_TRIAL_INTERVAL\b' <"$VAULT/runs.ts" || bad 6 "$VAULT/runs.ts does not export MODEL_TRIAL_INTERVAL"
fi
if [ -f "$SKILL" ]; then
	has_match -F 'MODEL_TRIAL_INTERVAL' <"$SKILL" || bad 6 "$SKILL does not name MODEL_TRIAL_INTERVAL"
	has_match -F -- '--trial' <"$SKILL" || bad 6 "$SKILL does not name --trial"
	has_match -iE 'floor below Opus' <"$SKILL" || bad 6 "$SKILL does not restrict trials to items with a floor below Opus"
fi
want_passed 6 model-picker.test.ts "S314 AC 6: trialAlternative picks another model at or above the floor for opus, haiku, and sonnet and skips Opus-floor tasks"
want_passed 6 runs.test.ts "S314 AC 6: modelHistory reports --trial picks apart from regular picks with their outcomes"

# --- Check 7: AC 8 and the fence ---
outside="$(grep -vE '^(\.claude/agents/|\.claude/skills/run-backlog/SKILL\.md$|scripts/backlog-vault/|docs/v3/LOOP\.md$|CLAUDE\.md$|changelog\.d/|scripts/verify-S314\.sh$)' "$TMP/changed" | grep -v '^$' || true)"
[ -z "$outside" ] || bad 7 "files outside the fence: $(tr '\n' ' ' <<<"$outside")"
graders="$(grep -E '^scripts/verify-[A-Z][0-9]+\.sh$' "$TMP/changed" | grep -vxF scripts/verify-S314.sh || true)"
[ -z "$graders" ] || bad 7 "other graders changed: $(tr '\n' ' ' <<<"$graders")"
has_match -xF scripts/verify-S314.sh <"$TMP/changed" || bad 7 "scripts/verify-S314.sh is not among S314's own files"
[ "$(story_snapshot_status S314)" = "done" ] || bad 7 "S314's snapshot does not record done (scripts/audit.sh story S314 writes it)"

report "verify-S314"
exit $?
