#!/usr/bin/env bash
# Grader for story S313 — target-driven backlog runs (/backlog-run-count, /backlog-run-through,
# /backlog-run-chain), target resolution, dependency/design chain computation, run limits and plan
# usage checks, parked-items re-check, and rule/skill updates. A commit-time proof of this story (S84).
# Contract: frame note 00, "Verify-script contract" (docs/v3/backlog/frame/). No network: every test
# runs offline against fixtures or temp dirs. No writes outside /tmp. Does its own checking (never
# `pnpm verify`, which `scripts/audit.sh story` runs and records for AC 8); runs only S313's Vitest
# files below, by path.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: three run skills (backlog-run-count, backlog-run-through, backlog-run-chain) with valid frontmatter pointing to run-backlog/SKILL.md; backlog/SKILL.md keeps list and status with no run [N] action"
check 2 "AC 2: resolveTarget resolves story/bug IDs, #N/N, GitHub issue links, and unique title words, returns candidates when ambiguous, and refuses done/superseded/triage/non-backlog targets (named tests pass)"
check 3 "AC 3: targetChain computes transitive depends_on and design chain via openOrder/deps leaving done out, grows/shrinks with backlog changes, and run-backlog SKILL states both target modes (named tests pass)"
check 4 "AC 4: limits (--started, --resolved, --for, --until, --usage) recorded by claims.ts run start, checked by reachedLimit on both sides of each edge, enforced by claim/item-start, and printed by runs.ts progress (named tests pass)"
check 5 "AC 5: plan usage reading from seven_day rate_limit_event (list_events) documented in run-backlog SKILL; reachedLimit tests below/at/above and missing reading pass"
check 6 "AC 6: run-backlog SKILL names re-checking parked items against rules (listing calls for overturning) before ending the run when nothing can move"
check 7 "AC 7: CLAUDE.md, docs/v3/LOOP.md and .claude/skills/ name the three new commands and have no /backlog run command or /run-backlog command line"
check 8 "AC 9 and the fence: only files inside S313's scope fence and scripts/verify-S313.sh changed; no other grader changed; S313's snapshot records done"

# The stage commit S313 is cut from.
BASE=0a9fd349b3625f6087571b1e2fdd3b4401e3ca63

TMP="$(mktemp -d /tmp/verify-S313.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
VAULT=scripts/backlog-vault

story_own_changed_files S313 "$BASE" . >"$TMP/changed"

# Grader's own rule (LOOP §7 checklist item 38): never pipe into grep -q under pipefail.
self_pipe="$(grep -nE '[|][[:space:]]*grep[[:space:]]+(-[a-zA-Z]*q|--quiet)' "$0" || true)"
[ -z "$self_pipe" ] || bad 8 "scripts/verify-S313.sh pipes into grep -q: $self_pipe"

# --- Run S313's own Vitest files once, filtered to S313 ACs ---
TESTS=(./run-target.test.ts ./run-limits.test.ts ./claims.test.ts ./runs.test.ts)
have=()
for t in "${TESTS[@]}"; do [ -f "$VAULT/$t" ] && have+=("$t"); done
if [ "${#have[@]}" -gt 0 ]; then
	(cd "$VAULT" && GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 pnpm exec vitest run "${have[@]}" -t "S313 AC" --reporter=json --outputFile="$TMP/vault.json" >"$TMP/vault.log" 2>&1) ||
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

# --- Check 1: AC 1: Three run commands ---
for name in backlog-run-count backlog-run-through backlog-run-chain; do
	skill=".claude/skills/$name/SKILL.md"
	if [ ! -f "$skill" ]; then
		bad 1 "missing $skill"
		continue
	fi
	if ! fm_err="$(node --input-type=module -e '
		import fs from "node:fs";
		import { parse } from "yaml";
		const text = fs.readFileSync(process.argv[1], "utf8");
		const name = process.argv[2];
		const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n/.exec(text);
		if (!m) { console.log("no frontmatter"); process.exit(0); }
		let fm;
		try { fm = parse(m[1]); }
		catch (e) { console.log(e instanceof Error ? e.message : String(e)); process.exit(0); }
		if (!fm || typeof fm !== "object" || Array.isArray(fm)) {
			console.log("frontmatter is not a YAML mapping");
			process.exit(0);
		}
		if (fm.name !== name) {
			console.log(`name is not ${name}`);
		}
		if (typeof fm.description !== "string" || !fm.description.includes(`/${name}`)) {
			console.log(`description does not name /${name}`);
		}
	' "$skill" "$name")"; then
		bad 1 "$skill frontmatter: yaml parser failed"
	elif [ -n "$fm_err" ]; then
		bad 1 "$skill frontmatter: $(tr '\n' '; ' <<<"$fm_err")"
	fi
	has_match -F '.claude/skills/run-backlog/SKILL.md' <"$skill" || bad 1 "$skill does not point to .claude/skills/run-backlog/SKILL.md"
	if has_match -E '^## [0-6]\.' <"$skill"; then
		bad 1 "$skill copies run-backlog procedure steps"
	fi
done

if [ -f .claude/skills/backlog/SKILL.md ]; then
	has_match -E '^## list N$' <.claude/skills/backlog/SKILL.md || bad 1 "backlog/SKILL.md missing ## list N"
	has_match -E '^## status$' <.claude/skills/backlog/SKILL.md || bad 1 "backlog/SKILL.md missing ## status"
	if has_match -E '^## run\b' <.claude/skills/backlog/SKILL.md; then
		bad 1 "backlog/SKILL.md still has a ## run action"
	fi
	if has_match -F 'run [N]' <.claude/skills/backlog/SKILL.md; then
		bad 1 "backlog/SKILL.md still mentions run [N]"
	fi
	has_match -F '/backlog list <N> | status' <.claude/skills/backlog/SKILL.md || bad 1 "backlog/SKILL.md usage line does not name '/backlog list <N> | status'"
	for cmd in /backlog-run-count /backlog-run-through /backlog-run-chain; do
		has_match -F "$cmd" <.claude/skills/backlog/SKILL.md || bad 1 "backlog/SKILL.md does not name $cmd"
	done
else
	bad 1 "missing .claude/skills/backlog/SKILL.md"
fi
[ -f .claude/skills/run-backlog/SKILL.md ] || bad 1 "missing .claude/skills/run-backlog/SKILL.md"

# --- Check 2: AC 2: Target resolution ---
if ! { [ -f "$VAULT/run-target.ts" ] && has_match -E '^export function resolveTarget\(' <"$VAULT/run-target.ts"; }; then
	bad 2 "$VAULT/run-target.ts does not export resolveTarget"
fi
want_passed 2 run-target.test.ts "S313 AC 2: resolves exact story ID (upper and lower case), bug ID, issue number (#N and N), and GitHub issue link"
want_passed 2 run-target.test.ts "S313 AC 2: resolves words matching a single open story or bug title, and returns every candidate when ambiguous"
want_passed 2 run-target.test.ts "S313 AC 2: refuses targets that are done, superseded, triage, or not a story or bug, with the reason"

# --- Check 3: AC 3: The two target modes ---
if ! { [ -f "$VAULT/run-target.ts" ] && has_match -E '^export function targetChain\(' <"$VAULT/run-target.ts"; }; then
	bad 3 "$VAULT/run-target.ts does not export targetChain"
fi
if [ -f "$VAULT/run-target.ts" ]; then
	has_match -F '"./search.ts"' <"$VAULT/run-target.ts" || bad 3 "$VAULT/run-target.ts does not import from ./search.ts"
	has_match -F 'openOrder(' <"$VAULT/run-target.ts" || bad 3 "$VAULT/run-target.ts does not call openOrder from search.ts"
	has_match -F 'deps(' <"$VAULT/run-target.ts" || bad 3 "$VAULT/run-target.ts does not call deps from search.ts"
fi
want_passed 3 run-target.test.ts "S313 AC 3: targetChain follows depends_on and design links three links deep, leaves done items out, and uses openOrder"
want_passed 3 run-target.test.ts "S313 AC 3: targetChain shrinks when a dependency is dropped and grows when one is added"
if [ -f .claude/skills/run-backlog/SKILL.md ]; then
	has_match -F '/backlog-run-through' <.claude/skills/run-backlog/SKILL.md || bad 3 "run-backlog/SKILL.md does not describe /backlog-run-through"
	has_match -F '/backlog-run-chain' <.claude/skills/run-backlog/SKILL.md || bad 3 "run-backlog/SKILL.md does not describe /backlog-run-chain"
	has_match -iE 'recomput|re-comput' <.claude/skills/run-backlog/SKILL.md || bad 3 "run-backlog/SKILL.md does not say to recompute the chain after merges and review edits"
fi

# --- Check 4: AC 4: Limits ---
if ! { [ -f "$VAULT/run-limits.ts" ] && has_match -E '^export function reachedLimit\(' <"$VAULT/run-limits.ts"; }; then
	bad 4 "$VAULT/run-limits.ts does not export reachedLimit"
fi
want_passed 4 run-limits.test.ts "S313 AC 4: reachedLimit checks started, resolved, duration (--for), end time (--until in owner time zone and ISO), and usage on both sides of each edge"
want_passed 4 run-limits.test.ts "S313 AC 4: old journals without mode, target or limits read as a count run with N"
want_passed 4 claims.test.ts "S313 AC 4: run start rejects invalid mode, target and limit flags without writing a journal"
want_passed 4 claims.test.ts "S313 AC 4: run start records mode, target and limits, and claim / item-start refuse a new item at a started-items limit writing nothing"
want_passed 4 claims.test.ts "S313 AC 4: count run keeps its N with limits and enforces min(N, --started)"
want_passed 4 runs.test.ts "S313 AC 4: runs.ts progress prints the mode, target and each limit with how much of it is used"

# --- Check 5: AC 5: Plan usage ---
if [ -f .claude/skills/run-backlog/SKILL.md ]; then
	has_match -F 'list_events' <.claude/skills/run-backlog/SKILL.md || bad 5 "run-backlog/SKILL.md does not name list_events"
	has_match -F 'rate_limit_event' <.claude/skills/run-backlog/SKILL.md || bad 5 "run-backlog/SKILL.md does not name rate_limit_event"
	has_match -F 'utilization' <.claude/skills/run-backlog/SKILL.md || bad 5 "run-backlog/SKILL.md does not name utilization"
	has_match -iE -- '--usage.*refuses to start|refuses to start.*--usage' <.claude/skills/run-backlog/SKILL.md || bad 5 "run-backlog/SKILL.md does not describe --usage refusal when no reading can be had"
fi
want_passed 5 run-limits.test.ts "S313 AC 5: reachedLimit checks plan usage below, at, and above the limit, refuses when no reading is available, and extracts seven_day utilization from rate_limit_event"

# --- Check 6: AC 6: When nothing can move ---
if [ -f .claude/skills/run-backlog/SKILL.md ]; then
	ac6_para="$(grep -F '**When nothing can move' .claude/skills/run-backlog/SKILL.md || true)"
	if [ -z "$ac6_para" ]; then
		bad 6 "run-backlog/SKILL.md is missing the 'When nothing can move' paragraph"
	else
		has_match -iE 're-check|recheck' <<<"$ac6_para" || bad 6 "run-backlog/SKILL.md AC 6 paragraph does not name re-checking parked items against the rules"
		has_match -F 'overturning' <<<"$ac6_para" || bad 6 "run-backlog/SKILL.md AC 6 paragraph does not say to list resumed rule-settled calls for overturning"
		has_match -iE 'still parked.*end|only when.*still parked' <<<"$ac6_para" || bad 6 "run-backlog/SKILL.md AC 6 paragraph does not say the run ends only when every remaining item is still parked"
	fi
fi

# --- Check 7: AC 7: The rules name the new commands ---
old_backlog_run="$(grep -rnE '/backlog run\b' CLAUDE.md docs/v3/LOOP.md .claude/skills/ || true)"
[ -z "$old_backlog_run" ] || bad 7 "found '/backlog run' command: $(head -c 300 <<<"$old_backlog_run")"

old_run_backlog_cmd="$(grep -rnE 'types? `/run-backlog`|types? /run-backlog|/run-backlog[[:space:]]+\[?N\]?|what `/run-backlog`|what /run-backlog' CLAUDE.md docs/v3/LOOP.md .claude/skills/ || true)"
[ -z "$old_run_backlog_cmd" ] || bad 7 "found '/run-backlog' command instruction: $(head -c 300 <<<"$old_run_backlog_cmd")"

# In our edited docs and run skills, no bare /run-backlog command remains at all (file paths like .claude/skills/run-backlog/SKILL.md stay).
old_in_edited="$(grep -rnE '(^|[^a-zA-Z0-9_/.-])/run-backlog\b' CLAUDE.md docs/v3/LOOP.md .claude/skills/backlog/SKILL.md .claude/skills/run-backlog/SKILL.md .claude/skills/backlog-run-count/SKILL.md .claude/skills/backlog-run-through/SKILL.md .claude/skills/backlog-run-chain/SKILL.md 2>/dev/null || true)"
[ -z "$old_in_edited" ] || bad 7 "found '/run-backlog' in edited docs/skills: $(head -c 300 <<<"$old_in_edited")"

for f in CLAUDE.md docs/v3/LOOP.md .claude/skills/backlog/SKILL.md .claude/skills/run-backlog/SKILL.md; do
	for cmd in /backlog-run-count /backlog-run-through /backlog-run-chain; do
		has_match -F "$cmd" <"$f" || bad 7 "$f does not name $cmd"
	done
done

# --- Check 8: AC 9 and the fence ---
outside="$(grep -vE '^(\.claude/skills/backlog/SKILL\.md$|\.claude/skills/run-backlog/SKILL\.md$|\.claude/skills/backlog-run-count/|\.claude/skills/backlog-run-through/|\.claude/skills/backlog-run-chain/|scripts/backlog-vault/|CLAUDE\.md$|docs/v3/LOOP\.md$|changelog\.d/|scripts/verify-S313\.sh$)' "$TMP/changed" | grep -v '^$' || true)"
[ -z "$outside" ] || bad 8 "files outside the fence: $(tr '\n' ' ' <<<"$outside")"
graders="$(grep -E '^scripts/verify-[A-Z][0-9]+\.sh$' "$TMP/changed" | grep -vxF scripts/verify-S313.sh || true)"
[ -z "$graders" ] || bad 8 "other graders changed: $(tr '\n' ' ' <<<"$graders")"
has_match -xF scripts/verify-S313.sh <"$TMP/changed" || bad 8 "scripts/verify-S313.sh is not among S313's own files"
[ "$(story_snapshot_status S313)" = "done" ] || bad 8 "S313's snapshot does not record done (scripts/audit.sh story S313 writes it)"

report "verify-S313"
exit $?
