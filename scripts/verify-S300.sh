#!/usr/bin/env bash
# Grader for story S300 — BT keeps each plate appearance: one row per plate appearance (plateAppearanceFacts), stored in
# S233's per-game write and by a resumable older-seasons pass over every stored season (the owner's "Every season
# stored"), labelled and copied like S233's tables, one function counting a matchup (batterVsPitcher) and one per-game
# row of every batter's history against every opposing pitcher (matchupHistoryForGame), and the bench and bullpen on
# the snapshot. A commit-time proof of this story (S84). Contract: frame note 00, "Verify-script contract"
# (docs/v3/backlog/frame/). No network. No writes outside /tmp. Does its own checking (never `pnpm verify`); runs only
# the story-scoped Vitest tests named below (tagged "S300 AC <n>").

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: the story's **Owner answer (depth):** line records \"Every season stored\"; the older-seasons pass's own added lines call no MlbStatsClient (stored documents only)"
check 2 "AC 2: packages/domain exports plateAppearanceFacts(snapshot), whose flags come only through isPlateAppearance, isAtBat, isHit, totalBases, isStrikeout and isWalk (no home-run predicate or code of its own); tests 'S300 AC 2' (the 823823 table test included) pass"
check 3 "AC 3: a PlateAppearanceRepository port; Postgres and in-memory adapters; one migration creating plate_appearance_facts and the older pass's cursor table; S233's replaceGameFacts writes plate_appearance_facts in its one statement; PLAYER_FACTS_EXTRACTOR_VERSION raised to 5; the older-seasons pass is a cron scope of its own (job plate-appearance-history) with a named idle bound; the shared contract has an 'S300 AC 3' case; tests 'S300 AC 3' pass"
check 4 "AC 4: the classification manifest labels both adapters and the new tables kind \"none\"; COPY_RULES gives the new tables neverCopied and NEVER_COPIED_WHY names them; baseball-copy.test.ts lists them; seed writes the rows; tests 'S300 AC 4' pass"
check 5 "AC 5: batterVsPitcher(rows) in packages/domain; matchupHistoryForGame in functions/src with its per-game table (watermark, earliest season); the migration indexes plate_appearance_facts (batter_id, pitcher_id, official_date); no public route; tests 'S300 AC 5' pass"
check 6 "AC 6: BoxscoreTeam carries bench and bullpen, mapped in functions/src/mappers/live.ts; openapi/bt-api.v1.json and web/src/api/generated/bt-api.v1.ts carry them; pnpm api:breaking exits 0; tests 'S300 AC 6' pass"
check 7 "AC 7: the new domain module, port, service and migration say why (S300 and the owner's words); no coverage floor the story touches is lowered, and packages/domain's floors sit at its measured coverage rounded down"
check 8 "AC 8: S300's Status is done: its snapshot records done"
check 9 "each named function and constant has exactly one definition in non-test files under packages/ and functions/src/"
check 10 "S300 changed no file outside its fence (plus creating scripts/verify-S300.sh and its own records)"

# The commit S300's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=5d9e0e9bfc4a511ddc0cea2bcc00077e1ab06cd8

TMP="$(mktemp -d /tmp/verify-S300.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
MIG=functions/src/adapters/postgres/migrations
DOMAIN=packages/domain/src
PORTS=packages/ports/src
PA="$DOMAIN/plate-appearance-facts.ts"
SVC=functions/src/services/plate-appearances.ts

# Each unit's S300 tests run once (every test file under <unit>/src naming "S300 AC", no workerd files, filtered to the
# tests carrying it); run_tagged then reads that run's results.
run_unit() {
	local dir="$1" files out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	files="$(cd "$dir" && grep -rlF --include='*.test.ts' -- "S300 AC" src 2>/dev/null | grep -v '\.workerd\.test\.ts$')"
	[ -z "$files" ] && return
	# shellcheck disable=SC2086
	(cd "$dir" && pnpm exec vitest run $files -t "S300 AC" --coverage.enabled=false --reporter=json --outputFile="$out.json" >"$out.log" 2>&1) || true
}

# run_tagged <check> <unit dir> <tag> — fails unless that unit's run holds a test named <tag> and every such test passed.
run_tagged() {
	local id="$1" dir="$2" tag="$3" out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	if [ ! -f "$out.json" ]; then
		bad "$id" "$dir ran no S300 test:"; tail -10 "$out.log" 2>/dev/null | sed 's/^/        /'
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
	grep -rnE "(const|function|class) $1\b" packages functions/src --include='*.ts' --include='*.tsx' 2>/dev/null \
		| grep -vE '\.test\.tsx?:|/node_modules/|/dist/|/coverage/'
}

# The story's added lines in one file (committed on the branch, or uncommitted while unshipped).
added_lines() {
	story_own_diff S300 "$BASE" -U0 -- "$1" 2>/dev/null | grep -E '^\+' | grep -vE '^\+\+\+'
	git ls-files --others --exclude-standard -- "$1" | while IFS= read -r f; do sed 's/^/+/' "$f"; done
}

# --- Check 1: AC 1: how far back is the owner's ---
story_text="$(node scripts/backlog-vault/text-records.ts newest S300 2>/dev/null)"
grep -qE '^\*\*Owner answer \(depth\):\*\*.*Every season stored' <<<"$story_text" || bad 1 "the story's **Owner answer (depth):** line does not record \"Every season stored\""
if [ ! -f "$SVC" ]; then
	bad 1 "$SVC (the older-seasons pass) is missing"
else
	grep -qE 'MlbStatsClient|fetchGame|fetchSchedule|\bmlb\.' <<<"$(added_lines "$SVC")" && bad 1 "the older-seasons pass's added lines reach MLB (MlbStatsClient or an mlb.* call)"
fi

# --- Check 2: AC 2: one row per plate appearance ---
if [ ! -f "$PA" ]; then
	bad 2 "$PA is missing"
else
	grep -qE 'export function plateAppearanceFacts\(' "$PA" || bad 2 "$PA exports no plateAppearanceFacts"
	for f in isPlateAppearance isAtBat isHit totalBases isStrikeout isWalk; do
		grep -qE "\b$f\(" "$PA" || bad 2 "plateAppearanceFacts does not count through $f"
	done
	grep -qE '"home_run"|isHomeRun' "$PA" && bad 2 "$PA reads a home run itself (it must be a hit with totalBases 4)"
fi
grep -rqlE 'S300 AC 2' functions/src --include='*.test.ts' && grep -rlE 'S300 AC 2' functions/src --include='*.test.ts' | xargs grep -lqE 'live-823823' \
	|| bad 2 "no functions/src test 'S300 AC 2' reads the 823823 fixture"
run_tagged 2 packages/domain "S300 AC 2"
run_tagged 2 functions "S300 AC 2"

# --- Check 3: stored with the game's facts, and the older seasons' pass ---
grep -qE 'export interface PlateAppearanceRepository\b' "$PORTS"/*.ts 2>/dev/null || bad 3 "packages/ports has no PlateAppearanceRepository"
grep -rqE 'class PostgresPlateAppearanceRepository' functions/src/adapters/postgres/ || bad 3 "no PostgresPlateAppearanceRepository"
grep -rqE 'class InMemoryPlateAppearanceRepository' functions/src/adapters/memory/ || bad 3 "no InMemoryPlateAppearanceRepository"
grep -qE 'export const PLAYER_FACTS_EXTRACTOR_VERSION = 5;' "$DOMAIN/player-facts.ts" || bad 3 "PLAYER_FACTS_EXTRACTOR_VERSION is not raised to 5"
new_migs="$(story_own_diff S300 "$BASE" --name-only --diff-filter=A -- "$MIG"/*.sql; git ls-files --others --exclude-standard -- "$MIG"/*.sql)"
new_migs="$(sort -u <<<"$new_migs" | grep -v '^$')"
[ "$(grep -c . <<<"$new_migs")" = "1" ] || bad 3 "S300 adds $(grep -c . <<<"$new_migs") migrations (want one): $(tr '\n' ' ' <<<"$new_migs")"
m="$(cat $new_migs 2>/dev/null)"
for t in plate_appearance_facts plate_appearance_history game_matchup_history; do
	grep -qE "CREATE TABLE \"$t\"" <<<"$m" || bad 3 "the migration does not create $t"
done
paf="$(awk '/CREATE TABLE "plate_appearance_facts"/,/\);/' <<<"$m")"
for col in game_pk season official_date at_bat_index inning half batter_id pitcher_id bat_side pitch_hand outs_before on_first on_second on_third margin_before faced_in_game batter_home event_type rbi at_bat hit total_bases strikeout walk extractor_version; do
	grep -qF "\"$col\"" <<<"$paf" || bad 3 "plate_appearance_facts lacks $col"
done
# S233's statement writes the rows through the CTEs the older pass's statement shares (plateAppearanceWrites), gated on
# its record's write (`rec`), so the rows and the record land together or not at all.
rgf="$(awk '/async replaceGameFacts\(/,/^\t}$/' functions/src/adapters/postgres/repos.ts)"
paw="$(awk '/^function plateAppearanceWrites\(/,/^}$/' functions/src/adapters/postgres/repos.ts)"
{ grep -qE 'INSERT INTO plate_appearance_facts' <<<"$rgf" || { grep -qE 'plateAppearanceWrites\([^)]*rec' <<<"$rgf" && grep -qE 'INSERT INTO plate_appearance_facts' <<<"$paw"; }; } \
	|| bad 3 "PostgresPlayerFactsRepository.replaceGameFacts does not write plate_appearance_facts in its statement"
grep -qE 'job: "plate-appearance-history"' functions/src/worker.ts || bad 3 "worker.ts runs no cron scope with job \"plate-appearance-history\""
defs PLATE_APPEARANCE_HISTORY_IDLE_MAX_ROWS_READ | grep -qE 'export const PLATE_APPEARANCE_HISTORY_IDLE_MAX_ROWS_READ\b' || bad 3 "no named constant PLATE_APPEARANCE_HISTORY_IDLE_MAX_ROWS_READ"
[ -f "$SVC" ] && { grep -qE 'PLAYER_FACTS_STATEMENTS_PER_RUN' "$SVC" && grep -qE 'PLAYER_FACTS_GAMES_PER_RUN' "$SVC" || bad 3 "the older-seasons pass does not hold to PLAYER_FACTS_GAMES_PER_RUN and PLAYER_FACTS_STATEMENTS_PER_RUN"; }
grep -qE 'S300 AC 3' functions/src/adapters/repository-contract.ts 2>/dev/null || bad 3 "the shared repository contract has no 'S300 AC 3' case"
run_tagged 3 functions "S300 AC 3"

# --- Check 4: labelled and copied like S233's tables ---
CLS=functions/src/services/data-classification.ts
for k in InMemoryPlateAppearanceRepository PostgresPlateAppearanceRepository plate_appearance_facts plate_appearance_history game_matchup_history; do
	grep -qE "^\s*$k: \{" "$CLS" || bad 4 "$CLS does not label $k"
	awk -v k="$k" '$0 ~ "^[[:space:]]*" k ": [{]" {f=1} f && /kind:/ {print; exit}' "$CLS" | grep -qF 'kind: "none"' || bad 4 "$CLS does not label $k kind \"none\""
done
COPY=functions/src/services/baseball-copy.ts
for t in plate_appearance_facts plate_appearance_history game_matchup_history; do
	grep -qE "^\s*$t: \"neverCopied\"," "$COPY" || bad 4 "COPY_RULES does not give $t neverCopied"
	awk '/export const NEVER_COPIED_WHY/,/;$/' "$COPY" | grep -qF "$t" || bad 4 "NEVER_COPIED_WHY does not name $t"
	grep -qF "$t" functions/src/services/baseball-copy.test.ts || bad 4 "baseball-copy.test.ts does not list $t"
done
run_tagged 4 functions "S300 AC 4"

# --- Check 5: one function counts a matchup ---
grep -qE 'export function batterVsPitcher\(' "$PA" 2>/dev/null || bad 5 "$PA exports no batterVsPitcher"
grep -rqE 'export (async )?function matchupHistoryForGame\(' functions/src --include='*.ts' || bad 5 "functions/src has no matchupHistoryForGame"
mh="$(awk '/CREATE TABLE "game_matchup_history"/,/\);/' <<<"$m")"
for col in game_pk official_date watermark earliest_season lines; do
	grep -qF "\"$col\"" <<<"$mh" || bad 5 "game_matchup_history lacks $col"
done
grep -qE 'CREATE INDEX "[a-z_]+" ON "plate_appearance_facts" USING btree \("batter_id","pitcher_id","official_date"\)' <<<"$m" || bad 5 "the migration has no index on plate_appearance_facts (batter_id, pitcher_id, official_date)"
grep -qiE 'matchup' functions/src/handlers/api.ts packages/domain/src/api-routes.ts && bad 5 "a public route serves the matchup history (it has none; S303 reads it server-side)"
run_tagged 5 packages/domain "S300 AC 5"
run_tagged 5 functions "S300 AC 5"

# --- Check 6: the bench and bullpen on the game ---
bt="$(awk '/^export type BoxscoreTeam = \{/,/^\};/' "$DOMAIN/types.ts")"
for k in bench bullpen; do
	grep -qE "^\s*$k\?: number\[\];" <<<"$bt" || bad 6 "BoxscoreTeam has no optional $k: number[]"
	grep -qE "$k:" <<<"$(awk '/^function mapBoxscoreTeam\(/,/^}/' functions/src/mappers/live.ts)" || bad 6 "mapBoxscoreTeam does not map $k"
	node -e 'const s=require("./openapi/bt-api.v1.json"); const t=JSON.stringify(s.components?.schemas?.BoxscoreTeam ?? {}); process.exit(t.includes(`"${process.argv[1]}"`) ? 0 : 1)' "$k" || bad 6 "openapi/bt-api.v1.json's BoxscoreTeam has no $k"
	grep -qE "^\s*$k\?: number\[\];" web/src/api/generated/bt-api.v1.ts || bad 6 "web/src/api/generated/bt-api.v1.ts has no $k"
done
pnpm -s api:breaking >"$TMP/b.log" 2>&1 || { bad 6 "pnpm api:breaking fails:"; tail -8 "$TMP/b.log" | sed 's/^/        /'; }
run_tagged 6 functions "S300 AC 6"

# --- Check 7: comments and coverage ---
for f in "$PA" "$SVC" "$PORTS/repositories.ts" $new_migs; do
	[ -f "$f" ] || { bad 7 "$f is missing"; continue; }
	grep -qE 'S300' "$f" || bad 7 "$f's comments do not name S300"
done
for f in "$PA" "$SVC"; do
	[ -f "$f" ] || continue
	head -5 "$f" | grep -qE '^[[:space:]]*(/\*\*|\*)' || bad 7 "$f opens with no comment"
	grep -qF 'Every season stored' "$f" || bad 7 "$f does not quote the owner's answer (\"Every season stored\")"
	# Every exported function, type and constant carries a doc comment right above it.
	awk -v f="$f" '/^export (async )?(function|type|const|interface)/ { if (prev !~ /\*\/[[:space:]]*$/) print f ": " $0 } { if ($0 !~ /^[[:space:]]*$/) prev = $0 }' "$f" >"$TMP/undoc.log"
	[ -s "$TMP/undoc.log" ] && bad 7 "exports without a comment: $(head -3 "$TMP/undoc.log" | tr '\n' ' ')"
done
grep -qE 'plate_appearance_facts' <<<"$m" && grep -qiE '^-- .*(rows|MB|GB)' <<<"$m" || bad 7 "the migration's comment gives no expected rows and size estimate"
for cfg in functions/vitest.config.ts packages/domain/vitest.config.ts packages/ports/vitest.config.ts; do
	diff="$(story_own_diff S300 "$BASE" -U0 -- "$cfg" 2>/dev/null)"
	[ -z "$diff" ] && continue
	for k in lines statements functions branches; do
		old="$(grep -E "^-\s*$k:" <<<"$diff" | grep -oE '[0-9.]+' | head -1)"
		new="$(grep -E "^\+\s*$k:" <<<"$diff" | grep -oE '[0-9.]+' | head -1)"
		[ -n "$old" ] && [ -n "$new" ] && awk -v o="$old" -v n="$new" 'BEGIN{exit !(n < o)}' && bad 7 "$cfg lowers $k from $old to $new"
	done
done
DCOV="$TMP/domain-coverage"
(cd packages/domain && pnpm exec vitest run --coverage.enabled --coverage.reporter=json-summary --coverage.reportsDirectory="$DCOV" \
	--coverage.thresholds.lines=0 --coverage.thresholds.functions=0 --coverage.thresholds.branches=0 --coverage.thresholds.statements=0 >"$TMP/domain-coverage.log" 2>&1) || true
if [ ! -f "$DCOV/coverage-summary.json" ]; then
	bad 7 "packages/domain's coverage could not be measured: $(tail -3 "$TMP/domain-coverage.log")"
else
	for k in lines statements functions branches; do
		floor="$(grep -E "^\s*$k:" packages/domain/vitest.config.ts | grep -oE '[0-9.]+' | head -1)"
		measured="$(node -e 'console.log(require(process.argv[1]).total[process.argv[2]].pct)' "$DCOV/coverage-summary.json" "$k")"
		awk -v f="$floor" -v m="$measured" 'BEGIN{exit !(f < int(m))}' && bad 7 "packages/domain's $k floor $floor sits under its measured $measured rounded down (rule 21: raise it)"
	done
fi

# --- Check 8: Status done ---
[ "$(story_snapshot_status S300)" = "done" ] || bad 8 "S300's snapshot does not record Status done"

# --- Check 9: defined once ---
for n in plateAppearanceFacts batterVsPitcher matchupHistoryForGame extractOlderPlateAppearances PLAYER_FACTS_EXTRACTOR_VERSION PLATE_APPEARANCE_HISTORY_IDLE_MAX_ROWS_READ PostgresPlateAppearanceRepository InMemoryPlateAppearanceRepository; do
	c="$(defs "$n" | grep -c .)"
	[ "$c" = "1" ] || bad 9 "$n has $c definitions (want 1)"
done

# --- Check 10: fence ---
fence='^(packages/domain/|packages/ports/|functions/src/|functions/vitest\.config\.ts$|openapi/|web/src/api/generated/|docs/v3/backlog/|docs/v3/audit/|changelog\.d/S300\.md$|scripts/verify-S300\.sh$)'
while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -qE "$fence" <<<"$f" || bad 10 "outside the fence: $f"
done < <(story_own_changed_files S300 "$BASE" .)
git cat-file -e "$BASE:scripts/verify-S300.sh" 2>/dev/null && bad 10 "scripts/verify-S300.sh existed before S300 (it may only be created)"

report "verify-S300"
exit $?
