#!/usr/bin/env bash
# Grader for story S237 — BT's own percentile rankings: one table of metrics, MLB's barrel rule counted in S233's pass,
# one ranking statement generated from the table, a cron step behind S233's batch gate, its counted cost, the route
# labelled as BT's, laws, copy and seed, and SAVANT-DATA's record. A commit-time proof of this story (S84). Contract:
# frame note 00, "Verify-script contract" (docs/v3/backlog/frame/). No network. No writes outside /tmp. Does its own
# checking (never `pnpm verify`); runs only the story-scoped Vitest tests named below (tagged "S237 AC <n>").

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: packages/domain exports PERCENTILE_METRICS (BT's own ids, label, side, value, direction, pool, minimum) with every batter and pitcher metric, the team-game rule (final F or O), the 2.1 and 1.25 lines and BAT_TRACKING_SWINGS_PER_TEAM_GAME; tests 'S237 AC 1' pass"
check 2 "AC 1a: isBarrelByMlbRule(launchSpeed, launchAngle) beside isHardHit; a barrels column (NOT NULL DEFAULT 0) added by one migration, in FACT_COLUMNS, the ports type and the double; PLAYER_FACTS_EXTRACTOR_VERSION raised to 3; tests 'S237 AC 1a' (boundaries, missing angle, 823823 beside isBarrel, the contract on both adapters) pass"
check 3 "AC 2: one function builds the ranking statement from PERCENTILE_METRICS (numeric percent rank, 0 shown as 1, upsert plus delete of absent keys, a compare-and-set or first-run insert state row every CTE joins); player_percentiles keyed (season, person_id, metric) and player_percentile_rankings; tests 'S237 AC 2' pass"
check 4 "AC 3: a cron step in its own scope (kind cron, job player-percentiles) in worker.ts, ranked only when factsBatchDue says so; tests 'S237 AC 3' pass"
check 5 "AC 4: no Savant or MLB file fetched, committed or parsed by this story; PERCENTILE_CLOSENESS_TOLERANCE defined here (at most 5)"
check 6 "AC 5: PERCENTILE_RANK_MAX_ROWS_READ, PERCENTILE_RANK_STATEMENTS_PER_RUN = 3 and PERCENTILE_CHECK_MAX_ROWS_READ = 2 + 2 named; the counted-cost tests 'S237 AC 5' pass at both sizes, each under a named timeout constant"
check 7 "AC 6: GET /api/v1/players/percentiles in ApiRoutes, api.ts (through parsePersonIds and PLAYER_DAILY_FIGURES_CACHE_CONTROL) and the spec (BT's own, may differ from Savant's), web types regenerated, pnpm api:breaking 0; tests 'S237 AC 6' pass"
check 8 "AC 7: the classification manifest labels both adapters and both tables none; COPY_RULES gives both tables neverCopied, NEVER_COPIED_WHY and baseball-copy.test.ts name them; seed.ts ranks; tests 'S237 AC 7' pass"
check 9 "AC 8: docs/v3/SAVANT-DATA.md's section on BT's own figures records the metric table, the barrel rule's interpolation, the cross-check's home in the private repository, and the cost counts and statements"
check 10 "AC 9: PERCENTILE_METRICS and isBarrelByMlbRule, factsBatchDue, servedSeason, parsePersonIds and PLAYER_DAILY_FIGURES_CACHE_CONTROL each have exactly one definition in non-test files under packages/ and functions/src/"
check 11 "AC 10: S237's Status is done: its snapshot records done"
check 12 "S237 changed no file outside its fence (plus creating scripts/verify-S237.sh and its own records)"

# The commit S237's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=02fa6c7b7a694de1632dd182cacf053008b3589a

TMP="$(mktemp -d /tmp/verify-S237.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
MIG=functions/src/adapters/postgres/migrations
DOMAIN=packages/domain/src
PORTS=packages/ports/src
REPOS=functions/src/adapters/postgres/repos.ts
MEM=functions/src/adapters/memory/repos.ts
SVC=functions/src/services/player-percentiles.ts

# Each unit's S237 tests run once (every test file under <unit>/src naming "S237 AC", no workerd files, plus the
# repository contract's runners, whose tests live in repository-contract.ts); run_tagged then reads that run's results.
run_unit() {
	local dir="$1" files out
	shift
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	files="$(cd "$dir" && { grep -rlF --include='*.test.ts' -- "S237 AC" src 2>/dev/null | grep -v '\.workerd\.test\.ts$'; printf '%s\n' "$@"; } | sort -u | grep -v '^$')"
	[ -z "$files" ] && return
	# shellcheck disable=SC2086
	(cd "$dir" && pnpm exec vitest run $files -t "S237 AC" --coverage.enabled=false --reporter=json --outputFile="$out.json" >"$out.log" 2>&1) || true
}

# run_tagged <check> <unit dir> <tag> — fails unless that unit's run holds a test named <tag> and every such test passed.
run_tagged() {
	local id="$1" dir="$2" tag="$3" out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	if [ ! -f "$out.json" ]; then
		bad "$id" "$dir ran no S237 test:"; tail -10 "$out.log" 2>/dev/null | sed 's/^/        /'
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
run_unit functions src/adapters/memory/repos.contract.test.ts src/adapters/postgres/repos.contract.test.ts &
wait

# defs <name> — the non-test definitions of <name> under packages/ and functions/src/.
defs() {
	grep -rnE "(const|function) $1\b" packages functions/src --include='*.ts' --include='*.tsx' 2>/dev/null \
		| grep -vE '\.test\.tsx?:|/node_modules/|/dist/|/coverage/'
}

# The story's one new migration and its SQL.
new_migs="$(story_own_diff S237 "$BASE" --name-only --diff-filter=A -- "$MIG"/*.sql; git ls-files --others --exclude-standard -- "$MIG"/*.sql)"
new_migs="$(sort -u <<<"$new_migs" | grep -v '^$')"
# shellcheck disable=SC2086
m="$([ -n "$new_migs" ] && cat $new_migs 2>/dev/null </dev/null)"
table() { awk -v t="CREATE TABLE \"$1\"" 'index($0, t) {f=1} f {print} f && /^\);/ {exit}' <<<"$m"; }

# --- Check 1: AC 1: one table of metrics ---
PM="$(defs PERCENTILE_METRICS | cut -d: -f1 | head -1)"
if [ -z "$PM" ]; then
	bad 1 "packages/domain exports no PERCENTILE_METRICS"
else
	case "$PM" in packages/domain/*) ;; *) bad 1 "PERCENTILE_METRICS is defined in $PM, not packages/domain" ;; esac
	grep -qE 'export const PERCENTILE_METRICS\b' "$PM" || bad 1 "$PM does not export PERCENTILE_METRICS"
	for id in batter_exit_velocity_avg batter_exit_velocity_max batter_hard_hit_rate batter_barrel_rate batter_strikeout_rate batter_walk_rate batter_whiff_rate batter_chase_rate batter_bat_speed_avg \
		pitcher_four_seam_speed pitcher_four_seam_spin pitcher_curveball_spin pitcher_extension pitcher_strikeout_rate pitcher_walk_rate pitcher_whiff_rate pitcher_chase_rate pitcher_exit_velocity_allowed pitcher_hard_hit_rate_allowed; do
		grep -qF "\"$id\"" "$PM" || bad 1 "PERCENTILE_METRICS has no metric $id"
	done
	grep -qiE 'xwoba|percent_rank_|brl_percent|"exit_velocity_avg"|k_percent' "$PM" && bad 1 "$PM names a Savant column (BT's own ids only)"
	for f in label side value direction pool minimum; do
		grep -qE "\b$f:" "$PM" || bad 1 "PERCENTILE_METRICS' entries carry no $f"
	done
	grep -qE 'QUALIFIED_PLATE_APPEARANCES_PER_TEAM_GAME = 2\.1;' "$PM" || bad 1 "no QUALIFIED_PLATE_APPEARANCES_PER_TEAM_GAME = 2.1"
	grep -qE 'QUALIFIED_BATTERS_FACED_PER_TEAM_GAME = 1\.25;' "$PM" || bad 1 "no QUALIFIED_BATTERS_FACED_PER_TEAM_GAME = 1.25"
	grep -qE 'export const BAT_TRACKING_SWINGS_PER_TEAM_GAME = [0-9.]+;' "$PM" || bad 1 "no BAT_TRACKING_SWINGS_PER_TEAM_GAME"
	grep -qE "TEAM_GAME_STATUS_CODES.*\[\"F\", \"O\"\]" "$PM" || bad 1 "no TEAM_GAME_STATUS_CODES = [\"F\", \"O\"] (a team game is one played to the end)"
fi
run_tagged 1 packages/domain "S237 AC 1:"

# --- Check 2: AC 1a: barrel rate by MLB's rule ---
grep -qE 'export function isBarrelByMlbRule\(launchSpeed: number( \| null)?( \| undefined)?, launchAngle: number' "$DOMAIN/play-predicates.ts" \
	|| bad 2 "$DOMAIN/play-predicates.ts (beside isHardHit) does not export isBarrelByMlbRule(launchSpeed, launchAngle)"
grep -qE '\bisBarrelByMlbRule\(' "$DOMAIN/player-facts.ts" || bad 2 "playerGameFacts does not count barrels through isBarrelByMlbRule"
grep -qE 'export const PLAYER_FACTS_EXTRACTOR_VERSION = 3;' "$DOMAIN/player-facts.ts" || bad 2 "PLAYER_FACTS_EXTRACTOR_VERSION is not raised to 3"
[ "$(grep -c . <<<"$new_migs")" = "1" ] || bad 2 "S237 adds $(grep -c . <<<"$new_migs") migrations (want one): $(tr '\n' ' ' <<<"$new_migs")"
grep -qE 'ALTER TABLE "player_game_facts" ADD COLUMN "barrels" integer DEFAULT 0 NOT NULL' <<<"$m" || bad 2 "the migration does not add player_game_facts.barrels integer NOT NULL DEFAULT 0"
grep -qE '\["barrels", "barrels", "integer"\]' "$REPOS" || bad 2 "FACT_COLUMNS has no barrels column"
grep -qE '\bbarrels\b' "$MEM" || bad 2 "the in-memory double does not hold barrels"
run_tagged 2 packages/domain "S237 AC 1a"
run_tagged 2 functions "S237 AC 1a"
run_tagged 2 functions "InMemoryPlayerFactsRepository — player facts contract (S233) S237 AC 1a"
run_tagged 2 functions "PostgresPlayerFactsRepository — player facts contract (S233) S237 AC 1a"

# --- Check 3: AC 2: one statement, generated from the table ---
pp="$(table player_percentiles)"
[ -n "$pp" ] || bad 3 "the migration does not create player_percentiles"
for col in season person_id metric value percentile; do
	grep -qF "\"$col\"" <<<"$pp" || bad 3 "player_percentiles lacks $col"
done
grep -qE 'CONSTRAINT "player_percentiles_season_person_id_metric_pk" PRIMARY KEY\("season","person_id","metric"\)' <<<"$m" || bad 3 "player_percentiles is not keyed (season, person_id, metric)"
ppr="$(table player_percentile_rankings)"
[ -n "$ppr" ] || bad 3 "the migration does not create player_percentile_rankings"
for col in season watermark ranked_at; do
	grep -qF "\"$col\"" <<<"$ppr" || bad 3 "player_percentile_rankings lacks $col"
done
rank_fn="$(awk '/^export function playerPercentileRankStatement\(/,/^\}$/' "$REPOS")"
if [ -z "$rank_fn" ]; then
	bad 3 "$REPOS has no playerPercentileRankStatement"
else
	grep -qF 'PERCENTILE_METRICS' <<<"$rank_fn" || bad 3 "the ranking statement is not built from PERCENTILE_METRICS"
	grep -qF '::numeric' <<<"$rank_fn" || bad 3 "the ranking statement does not compute its percent rank as numeric"
	grep -qE 'GREATEST\(1,' <<<"$rank_fn" || bad 3 "the ranking statement does not show 0 as 1"
	grep -qE 'ON CONFLICT \(season, person_id, metric\) DO UPDATE' <<<"$rank_fn" || bad 3 "the ranking statement does not upsert on (season, person_id, metric)"
	grep -qE 'DELETE FROM player_percentiles' <<<"$rank_fn" || bad 3 "the ranking statement does not delete the season's absent keys"
	grep -qE 'ON CONFLICT DO NOTHING' <<<"$rank_fn" || bad 3 "a season's first ranking is not an INSERT … ON CONFLICT DO NOTHING"
	grep -qE 'UPDATE player_percentile_rankings' <<<"$rank_fn" || bad 3 "the ranking's state row is not a compare-and-set UPDATE"
	grep -qE '[0-9]\.[0-9]|\b2\.1\b|\b1\.25\b' <<<"$rank_fn" && bad 3 "the ranking statement writes a pool line itself rather than reading it from the table"
fi
# No TypeScript copy of the formula: no percent rank computed outside the statement in non-test code. Captured first,
# then tested: a `grep -q` at the end of the pipe would close it at its first match, and under `pipefail` the writers'
# SIGPIPE (141) would read as "no match" and pass broken code.
copies="$(grep -rnE '\(pool(Size)? - 1\)|/ \(count - 1\)' packages functions/src --include='*.ts' 2>/dev/null | grep -vE '\.test\.ts:' | grep -vF "$REPOS:")"
[ -n "$copies" ] && bad 3 "a TypeScript copy of the percent-rank formula exists: $(head -3 <<<"$copies" | tr '\n' ' ')"
grep -qE 'class InMemoryPlayerPercentileRepository' "$MEM" || bad 3 "no InMemoryPlayerPercentileRepository"
grep -qE 'class PostgresPlayerPercentileRepository' "$REPOS" || bad 3 "no PostgresPlayerPercentileRepository"
grep -qE 'export interface PlayerPercentileRepository\b' "$PORTS/repositories.ts" || bad 3 "packages/ports has no PlayerPercentileRepository"
run_tagged 3 functions "S237 AC 2"

# --- Check 4: AC 3: ranked only when facts changed ---
grep -qE 'job: "player-percentiles"' functions/src/worker.ts || bad 4 "worker.ts runs no cron scope with job \"player-percentiles\""
grep -qE '\bfactsBatchDue\(' "$SVC" 2>/dev/null || bad 4 "$SVC does not ask S233's factsBatchDue"
grep -qE '\bservedSeason\(' "$SVC" 2>/dev/null || bad 4 "$SVC does not choose its season through servedSeason"
run_tagged 4 functions "S237 AC 3"

# --- Check 5: AC 4: the cross-check lives in the private repository ---
story_own_diff S237 "$BASE" --name-only --diff-filter=A -- fixtures/ >"$TMP/fx" 2>/dev/null
git ls-files --others --exclude-standard -- fixtures/ >>"$TMP/fx"
grep -iqE 'savant|percentile|bat-track|exit-velocity|stats-season' "$TMP/fx" && bad 5 "S237 commits a Savant or MLB recording: $(grep -iE 'savant|percentile|bat-track|exit-velocity|stats-season' "$TMP/fx" | tr '\n' ' ')"
# Captured first, then tested (as check 3's copies): the story's diff is hundreds of KB, so a `grep -q` ending the pipe
# would SIGPIPE its writers and pass a match found early.
added="$(story_own_diff S237 "$BASE" -- functions/src packages 2>/dev/null | grep -E '^\+')"
grep -qiE 'baseballsavant|percentile-rankings\?|\.csv\b' <<<"$added" && bad 5 "S237 adds code that reads a Savant CSV or fetches from Savant"
grep -qE 'export const PERCENTILE_CLOSENESS_TOLERANCE = [1-5];' <<<"$(defs PERCENTILE_CLOSENESS_TOLERANCE)" || bad 5 "no PERCENTILE_CLOSENESS_TOLERANCE of at most 5 points"

# --- Check 6: AC 5: cost, counted ---
for c in PERCENTILE_RANK_MAX_ROWS_READ PERCENTILE_RANK_STATEMENTS_PER_RUN PERCENTILE_CHECK_MAX_ROWS_READ; do
	grep -qE "export const $c\b" <<<"$(defs "$c")" || bad 6 "no named constant $c"
done
grep -qE '= 3;' <<<"$(defs PERCENTILE_RANK_STATEMENTS_PER_RUN)" || bad 6 "PERCENTILE_RANK_STATEMENTS_PER_RUN is not 3"
grep -qE '= 2 \+ 2;' <<<"$(defs PERCENTILE_CHECK_MAX_ROWS_READ)" || bad 6 "PERCENTILE_CHECK_MAX_ROWS_READ is not 2 + 2"
grep -qE 'const [A-Z_]*TIMEOUT_MS = ' functions/src/services/player-percentiles.test.ts 2>/dev/null || bad 6 "the generated-database tests carry no named timeout constant"
run_tagged 6 functions "S237 AC 5"
run_tagged 6 functions "S237 AC 5: at 2,430 games"
run_tagged 6 functions "S237 AC 5: at 4,860 games"

# --- Check 7: AC 6: served, labelled as BT's ---
ROUTE='GET /api/v1/players/percentiles'
grep -qF "\"$ROUTE\":" "$DOMAIN/api-routes.ts" || bad 7 "ApiRoutes has no $ROUTE"
route_src="$(awk '/route: "GET \/api\/v1\/players\/percentiles"/,/^\t\},$/' functions/src/handlers/api.ts)"
if [ -z "$route_src" ]; then
	bad 7 "api.ts serves no $ROUTE"
else
	grep -qF 'parsePersonIds(' <<<"$route_src" || bad 7 "the route does not read personIds through parsePersonIds"
	grep -qF 'PLAYER_PROFILES_MAX_IDS' <<<"$route_src" || bad 7 "the route does not cap ids at PLAYER_PROFILES_MAX_IDS"
	grep -qF 'PLAYER_DAILY_FIGURES_CACHE_CONTROL' <<<"$route_src" || bad 7 "the route is not cached through PLAYER_DAILY_FIGURES_CACHE_CONTROL"
fi
SPEC=openapi/bt-api.v1.json
node -e '
	const spec = require(require("path").resolve(process.argv[1]));
	const op = spec.paths["/api/v1/players/percentiles"]?.get;
	if (!op) { console.log("the spec has no /api/v1/players/percentiles"); process.exit(1); }
	const text = JSON.stringify(op);
	for (const [re, why] of [[/BT.s own/i, "BT'"'"'s own"], [/Savant/, "Savant"], [/differ/i, "may differ"]])
		if (!re.test(text)) { console.log("its description does not say " + why); process.exit(1); }
' "$SPEC" >"$TMP/spec.log" 2>&1 || bad 7 "$(cat "$TMP/spec.log")"
grep -qF '"/api/v1/players/percentiles"' web/src/api/generated/bt-api.v1.ts 2>/dev/null || bad 7 "web/src/api/generated/ is not regenerated with the route"
git diff --quiet "$BASE" -- openapi/bt-api.v1.baseline.json 2>/dev/null || bad 7 "the frozen baseline spec changed"
pnpm -s api:breaking >"$TMP/b.log" 2>&1 || { bad 7 "pnpm api:breaking failed:"; tail -8 "$TMP/b.log" | sed 's/^/        /'; }
run_tagged 7 functions "S237 AC 6"

# --- Check 8: AC 7: laws, copy and seed ---
CLS=functions/src/services/data-classification.ts
for k in InMemoryPlayerPercentileRepository PostgresPlayerPercentileRepository player_percentiles player_percentile_rankings; do
	grep -qE "^\s*$k: \{" "$CLS" || bad 8 "$CLS does not label $k"
	grep -qF 'kind: "none"' <<<"$(awk -v k="$k" '$0 ~ "^[[:space:]]*" k ": [{]" {f=1} f && /kind:/ {print; exit}' "$CLS")" || bad 8 "$CLS does not label $k kind \"none\""
done
COPY=functions/src/services/baseball-copy.ts
for t in player_percentiles player_percentile_rankings; do
	grep -qE "^\s*$t: \"neverCopied\"," "$COPY" || bad 8 "COPY_RULES does not give $t neverCopied"
	grep -qF "$t" <<<"$(awk '/export const NEVER_COPIED_WHY/,/;$/' "$COPY")" || bad 8 "NEVER_COPIED_WHY does not name $t"
	grep -qF "$t" functions/src/services/baseball-copy.test.ts || bad 8 "baseball-copy.test.ts does not list $t"
done
grep -qE 'seedPlayerPercentiles\(' functions/src/services/seed.ts || bad 8 "seed.ts does not rank (seedPlayerPercentiles)"
run_tagged 8 functions "S237 AC 7"

# --- Check 9: AC 8: SAVANT-DATA ---
SD=docs/v3/SAVANT-DATA.md
sec="$(awk '/^## .*BT.s own figures/{f=1; print; next} /^## /{f=0} f' "$SD")"
if [ -z "$sec" ]; then
	bad 9 "$SD has no '## … BT's own figures' section"
else
	grep -qF 'PERCENTILE_METRICS' <<<"$sec" || bad 9 "the section does not record the metric table (PERCENTILE_METRICS)"
	grep -qF 'BAT_TRACKING_SWINGS_PER_TEAM_GAME' <<<"$sec" || bad 9 "the section does not record the bat-tracking line"
	grep -qF 'isBarrelByMlbRule' <<<"$sec" && grep -qiE 'interpolat|linearly' <<<"$sec" || bad 9 "the section does not state the barrel rule's interpolation as BT's reading"
	grep -qiE 'baseball-theater-savant|private (Savant )?repositor' <<<"$sec" || bad 9 "the section does not say the cross-check lives in the private Savant repository"
	for c in PERCENTILE_RANK_MAX_ROWS_READ PERCENTILE_CHECK_MAX_ROWS_READ; do
		grep -qF "$c" <<<"$sec" || bad 9 "the section does not give $c"
	done
	grep -qiE 'Neon' <<<"$sec" && grep -qiE 'CPU' <<<"$sec" && grep -qF '60 s' <<<"$sec" || bad 9 "the section does not state the Neon compute, the Worker CPU and Hyperdrive's 60 s"
fi

# --- Check 10: defined once ---
for n in PERCENTILE_METRICS isBarrelByMlbRule factsBatchDue servedSeason parsePersonIds PLAYER_DAILY_FIGURES_CACHE_CONTROL; do
	c="$(defs "$n" | grep -c .)"
	[ "$c" = "1" ] || bad 10 "$n has $c definitions (want 1)"
done

# --- Check 11: Status done ---
[ "$(story_snapshot_status S237)" = "done" ] || bad 11 "S237's snapshot does not record Status done"

# --- Check 12: fence ---
fence='^(fixtures/|packages/domain/|packages/ports/|functions/src/|functions/vitest\.config\.ts$|openapi/|web/src/api/|docs/v3/SAVANT-DATA\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/S237\.md$|scripts/verify-S237\.sh$)'
while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -qE "$fence" <<<"$f" || bad 12 "outside the fence: $f"
done < <(story_own_changed_files S237 "$BASE" .)
own_added="$(story_own_diff S237 "$BASE" --name-status --diff-filter=A -- scripts/verify-S237.sh)"
[ -n "$own_added" ] || [ -n "$(git ls-files --others --exclude-standard -- scripts/verify-S237.sh)" ] || bad 12 "scripts/verify-S237.sh was not created by S237"

report "verify-S237"
exit $?
