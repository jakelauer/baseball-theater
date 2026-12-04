#!/usr/bin/env bash
# Grader for story S176 — AI groundwork: a provider port (AC 1), four provider adapters and a stub (AC 2), models as
# configuration (AC 3), a dated price table and one cost function (AC 4), the $100 monthly cap with its 80% alert and
# hard stop (AC 5), the verification loop with its escalation and daily failure email (AC 6), the cache key and retries
# (AC 7), the log, the owner's corrections and the training export (AC 8), one answer shape (AC 9) and Status (AC 10).
# A commit-time proof of this story (S84). Contract: frame note 00, "Verify-script contract". No network. No writes
# outside /tmp. Does its own checking (never `pnpm verify`); runs only the story-scoped Vitest tests named "S176 AC <n>".
# Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q` (pipefail and SIGPIPE).

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: packages/ports declares AiModelClient.generate (model, cacheable instructions, input, JSON schema, max output, effort) answering output, usage (input, cached input, cache write, output), model and provider; nothing in packages/domain or packages/ports names a provider SDK or URL; tests 'S176 AC 1' pass"
check 2 "AC 2: functions/src/adapters/ai/ holds Anthropic, OpenAI, Gemini, Workers AI and stub adapters over fetch; every provider has a fixture in fixtures/ai/ recorded live (recordedLive true); no package manifest gains a dependency; tests 'S176 AC 2' pass (success, refusal or error status, schema retry, usage, no key-shaped string in fixtures/ai/)"
check 3 "AC 3: one config read (readAiConfig) gives each job a writer and checker and one escalation model from wrangler.jsonc vars; a same-provider job logs a warning; tests 'S176 AC 3' pass"
check 4 "AC 4: packages/domain exports a dated AI_PRICES (claude-fable-5-2 among them) and aiCallCost; tests 'S176 AC 4' pass (cache, batch, missing model refused, thinking as output, every configured model priced)"
check 5 "AC 5: AI_MONTHLY_CAP_USD = 100 and AI_ALERT_SHARE = 0.8 quote the owner; AiSpendRepository (Postgres with one new migration, memory) passes one contract run on both; aiBudgetState is one domain function; tests 'S176 AC 5' pass"
check 6 "AC 6: writeVerified in functions/src/services/ is the one way AI text is made; checkFactsByRule is one pure domain function; AI_MAX_REVISIONS = 3 quotes the owner; the failure-day table is labelled none; tests 'S176 AC 6' pass"
check 7 "AC 7: the item key holds job, subject, source version, prompt version and both models; AI_MAX_ATTEMPTS = 3; tests 'S176 AC 7' pass"
check 8 "AC 8: the two admin routes are in ApiRoutes, the OpenAPI spec and web/src/api/generated/; pnpm ai:export-training is a root script; the manifest labels the AI tables none; tests 'S176 AC 8' pass"
check 9 "AC 9: packages/domain exports AiOutputResponse and toAiOutputResponse; tests 'S176 AC 9' pass"
check 10 "AC 10: S176's snapshot records Status done (story_snapshot_status)"
check 11 "S176 changed no file outside its fence and nothing else under scripts/ or test/; the root package.json gains only the ai:export-training script"

# The commit S176's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=115b96238b94becf922955fd0e26dbd65cec8622

TMP="$(mktemp -d /tmp/verify-S176.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
DOMAIN=packages/domain/src
PORTS=packages/ports/src
AI=functions/src/adapters/ai
MIG=functions/src/adapters/postgres/migrations
MANIFEST=functions/src/services/data-classification.ts

# Each unit's S176 tests run once (every test file under <unit>/src naming "S176 AC", no workerd files).
run_unit() {
	local dir="$1" files out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	files="$(cd "$dir" && grep -rlF --include='*.test.ts' -- "S176 AC" src 2>/dev/null | grep -v '\.workerd\.test\.ts$' | sort -u)"
	[ -z "$files" ] && return
	# shellcheck disable=SC2086
	(cd "$dir" && pnpm exec vitest run $files -t "S176 AC" --coverage.enabled=false --reporter=json --outputFile="$out.json" >"$out.log" 2>&1) || true
}

# run_tagged <check> <unit dir> <tag> — fails unless that unit's run holds a test named <tag> and every such test passed.
run_tagged() {
	local id="$1" dir="$2" tag="$3" out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	if [ ! -f "$out.json" ]; then
		bad "$id" "$dir ran no S176 test"
		return
	fi
	node -e '
		const r = require(process.argv[1]);
		const tag = process.argv[2];
		const tests = r.testResults.flatMap((f) => f.assertionResults).filter((t) => (t.ancestorTitles.join(" ") + " " + t.title).includes(tag));
		const failed = tests.filter((t) => t.status !== "passed");
		if (tests.length === 0) { console.log("no test names \"" + tag + "\""); process.exit(1); }
		if (failed.length) { console.log(failed.map((t) => t.title + ": " + t.status).join("; ")); process.exit(1); }
	' "$out.json" "$tag" >"$TMP/tag.log" 2>&1 || bad "$id" "$dir '$tag': $(cat "$TMP/tag.log")"
}

run_unit packages/domain &
run_unit functions &
wait

# defs <name> — the non-test definitions of <name> under packages/ and functions/src/.
defs() {
	grep -rnE "(const|function) $1\b" packages functions/src --include='*.ts' 2>/dev/null \
		| grep -vE '\.test\.ts:|/node_modules/|/dist/|/coverage/'
}

# --- Check 1: AC 1: the port ---
PORT_FILE=$PORTS/ai.ts
if [ ! -f "$PORT_FILE" ]; then
	bad 1 "$PORT_FILE is missing"
else
	p="$(cat "$PORT_FILE")"
	grep -qE 'export interface AiModelClient' <<<"$p" || bad 1 "no AiModelClient interface"
	grep -qE 'generate\(request: AiGenerateRequest\)' <<<"$p" || bad 1 "AiModelClient has no generate(request)"
	for f in model instructions cacheable input schema maxOutputTokens effort output provider; do
		grep -qE "\b$f\??:" <<<"$p" || bad 1 "the port names no field $f"
	done
	# The usage the port answers is the domain's one AiUsage (ADR-025: one definition), which the cost function reads too.
	grep -qE '\busage: AiUsage;' <<<"$p" || bad 1 "the port's result carries no usage: AiUsage"
	u="$(awk '/^export interface AiUsage/{f=1} f{print} f&&/^}/{exit}' "$DOMAIN/ai.ts" 2>/dev/null)"
	for f in inputTokens cachedInputTokens cacheWriteTokens outputTokens; do
		grep -qE "\b$f:" <<<"$u" || bad 1 "AiUsage names no field $f"
	done
	grep -qE 'export \* from "\./ai\.js"' "$PORTS/index.ts" || bad 1 "packages/ports does not export ai.ts"
fi
leak="$(grep -rnE '@anthropic-ai|from "openai"|@google/|api\.anthropic\.com|api\.openai\.com|generativelanguage\.googleapis\.com|api\.cloudflare\.com' packages/domain/src packages/ports/src 2>/dev/null)"
[ -z "$leak" ] || bad 1 "a provider SDK or URL in domain/ports: $(head -1 <<<"$leak")"
run_tagged 1 functions "S176 AC 1"

# --- Check 2: AC 2: adapters, fixtures, no dependency ---
for f in anthropic openai gemini workers-ai stub; do
	[ -f "$AI/$f.ts" ] || bad 2 "$AI/$f.ts is missing"
done
for f in anthropic openai gemini workers-ai; do
	[ -f "$AI/$f.ts" ] && ! grep -qE '\bfetch\b' "$AI/$f.ts" && bad 2 "$AI/$f.ts does not call fetch"
	fx="$(ls fixtures/ai/"$f"-*.json 2>/dev/null)"
	if [ -z "$fx" ]; then
		bad 2 "fixtures/ai/ has no $f fixture"
		continue
	fi
	while IFS= read -r file; do
		grep -qE '"recordedLive": true' "$file" || bad 2 "$file was not recorded live (recordedLive is not true; recording needs the provider's API key, BT_USE_LIVE_AI=1)"
	done <<<"$fx"
done
keys="$(grep -rnoE '(sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{30,}|sk-ant-[A-Za-z0-9_-]{10,})' fixtures/ai 2>/dev/null)"
[ -z "$keys" ] || bad 2 "a key-shaped string in fixtures/ai/"
deps="$(story_own_diff S176 "$BASE" -- '*package.json' 2>/dev/null | grep -E '^\+' | grep -vE '^\+\+\+ ' | grep -vE '"ai:export-training"')"
[ -z "$deps" ] || bad 2 "a package manifest gained more than the export script: $(head -1 <<<"$deps")"
run_tagged 2 functions "S176 AC 2"

# --- Check 3: AC 3: configuration ---
d="$(defs readAiConfig)"
[ "$(grep -c . <<<"$d")" = "1" ] || bad 3 "readAiConfig has $(grep -c . <<<"$d") definitions (want 1)"
grep -qE '"BT_AI_MODELS"' wrangler.jsonc || bad 3 "wrangler.jsonc names no BT_AI_MODELS var"
run_tagged 3 functions "S176 AC 3"

# --- Check 4: AC 4: prices ---
f=$DOMAIN/ai.ts
[ -f "$f" ] || bad 4 "$f is missing"
grep -qE 'export const AI_PRICES' "$f" 2>/dev/null || bad 4 "no AI_PRICES"
grep -qE 'export const AI_PRICES_AS_OF = "2026-' "$f" 2>/dev/null || bad 4 "AI_PRICES carries no date (AI_PRICES_AS_OF)"
grep -qF '"claude-fable-5-2"' "$f" 2>/dev/null || bad 4 "AI_PRICES has no row for the escalation model claude-fable-5-2"
[ "$(defs aiCallCost | grep -c .)" = "1" ] || bad 4 "aiCallCost is not one function"
run_tagged 4 packages/domain "S176 AC 4"
run_tagged 4 functions "S176 AC 4"

# --- Check 5: AC 5: the cap ---
grep -qE '^export const AI_MONTHLY_CAP_USD = 100;' "$f" 2>/dev/null || bad 5 "no AI_MONTHLY_CAP_USD = 100"
grep -qE '^export const AI_ALERT_SHARE = 0\.8;' "$f" 2>/dev/null || bad 5 "no AI_ALERT_SHARE = 0.8"
grep -qF 'More room for chat use; alert at 80%.' "$f" 2>/dev/null || bad 5 "the cap does not quote the owner's option"
[ "$(defs aiBudgetState | grep -c .)" = "1" ] || bad 5 "aiBudgetState is not one function"
grep -qE 'export interface AiSpendRepository' "$PORTS/ai.ts" 2>/dev/null || bad 5 "no AiSpendRepository port"
new_migs="$( { story_own_diff S176 "$BASE" --name-only --diff-filter=A -- "$MIG"/*.sql; git ls-files --others --exclude-standard -- "$MIG"/*.sql; } | sort -u | grep -v '^$')"
[ "$(grep -c . <<<"$new_migs")" = "1" ] || bad 5 "S176 adds $(grep -c . <<<"$new_migs") migrations (want 1)"
run_tagged 5 packages/domain "S176 AC 5"
run_tagged 5 functions "S176 AC 5"

# --- Check 6: AC 6: the loop ---
[ "$(defs writeVerified | grep -c .)" = "1" ] || bad 6 "writeVerified is not one function"
grep -qE 'export async function writeVerified' functions/src/services/*.ts 2>/dev/null || bad 6 "writeVerified is not in functions/src/services/"
[ "$(defs checkFactsByRule | grep -c .)" = "1" ] || bad 6 "checkFactsByRule is not one function"
grep -qE "^$DOMAIN/" <<<"$(defs checkFactsByRule)" || bad 6 "checkFactsByRule is not in packages/domain"
grep -qE '^export const AI_MAX_REVISIONS = 3;' "$f" 2>/dev/null || bad 6 "no AI_MAX_REVISIONS = 3"
grep -qF 'The number of revisions should be more than 2' "$f" 2>/dev/null || bad 6 "AI_MAX_REVISIONS does not quote the owner"
grep -qE 'ai_failure_days: \{' "$MANIFEST" || bad 6 "the manifest does not label ai_failure_days"
run_tagged 6 packages/domain "S176 AC 6"
run_tagged 6 functions "S176 AC 6"

# --- Check 7: AC 7: the cache ---
grep -qE '^export const AI_MAX_ATTEMPTS = 3;' "$f" 2>/dev/null || bad 7 "no AI_MAX_ATTEMPTS = 3"
for k in job subject sourceVersion promptVersion writerModel checkerModel; do
	grep -qE "\b$k:" "$f" 2>/dev/null || bad 7 "the item key names no $k"
done
run_tagged 7 functions "S176 AC 7"

# --- Check 8: AC 8: the log ---
for r in 'GET /api/v1/admin/ai-outputs' 'PUT /api/v1/admin/ai-outputs/:outputId/correction'; do
	grep -qF "\"$r\":" "$DOMAIN/api-routes.ts" || bad 8 "ApiRoutes lacks $r"
done
grep -rqF '/api/v1/admin/ai-outputs/{outputId}/correction' openapi/ 2>/dev/null || bad 8 "the OpenAPI spec lacks the correction route"
grep -rqF '/api/v1/admin/ai-outputs' web/src/api/generated/ 2>/dev/null || bad 8 "web/src/api/generated/ lacks the admin routes"
grep -qE '"ai:export-training": ' package.json || bad 8 "no root ai:export-training script"
for t in ai_items ai_rounds ai_spend; do
	grep -qE "^\s*$t: \{" "$MANIFEST" || bad 8 "the manifest does not label $t"
done
run_tagged 8 functions "S176 AC 8"

# --- Check 9: AC 9: one answer shape ---
grep -qE 'export (type|interface) AiOutputResponse<T>' "$f" 2>/dev/null || bad 9 "no AiOutputResponse<T>"
[ "$(defs toAiOutputResponse | grep -c .)" = "1" ] || bad 9 "toAiOutputResponse is not one function"
run_tagged 9 packages/domain "S176 AC 9"

# --- Check 10: Status done ---
[ "$(story_snapshot_status S176)" = "done" ] || bad 10 "S176's snapshot does not record Status done"

# --- Check 11: fence ---
fence='^(packages/domain/|packages/ports/|functions/src/|functions/vitest\.config\.ts$|fixtures/ai/|openapi/|web/src/api/generated/|web/src/api/generated\.types\.test\.ts$|wrangler\.jsonc$|package\.json$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/S176\.md$|scripts/verify-S176\.sh$)'
while IFS= read -r file; do
	[ -z "$file" ] && continue
	grep -qE "$fence" <<<"$file" || bad 11 "outside the fence: $file"
done < <(story_own_changed_files S176 "$BASE" .)
git cat-file -e "$BASE:scripts/verify-S176.sh" 2>/dev/null && bad 11 "scripts/verify-S176.sh existed before S176 (it may only be created)"
root="$(story_own_diff S176 "$BASE" -- package.json 2>/dev/null | grep -E '^[+-]' | grep -vE '^(\+\+\+|---) ')"
if [ -n "$root" ]; then
	grep -qvE '^\+\s*"ai:export-training": ' <<<"$root" && bad 11 "the root package.json changes more than one added ai:export-training script"
fi

report "verify-S176"
exit $?
