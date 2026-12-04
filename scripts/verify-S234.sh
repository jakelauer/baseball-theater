#!/usr/bin/env bash
# Grader for story S234 — every batter's batting stance from Baseball Savant's stance page (`/visuals/batting-stance`,
# `minSwings=1`): recorded once and trimmed in the private package (ADR-031), read there by field name, turned into BT's
# plate frame by one domain function, kept behind one repository port and one table, pulled weekly inside the
# `player-ids` cron job, served by `GET /api/v1/players/stances`, and written up in SAVANT-DATA. A commit-time proof of
# this story (S84). Contract: frame note 00, "Verify-script contract" (docs/v3/backlog/frame/). No network. No writes
# outside /tmp. Does its own checking (never `pnpm verify`); runs only the story-scoped Vitest tests named below (tagged
# "S234 AC <n>"), and the private package's own `pnpm test` (AC 1 and AC 2 are its tests, ADR-031 rule 1).
#
# Where the package is (ADR-031): the directory `BT_SAVANT_DIR` names, else `baseball-theater-savant` beside the main
# checkout (outside this tree, worktrees included). Without it, the package's parts of checks 1 and 2 print
# `SKIPPED: private package tests (no package)` and pass, unless `BT_SAVANT_REQUIRE_PACKAGE=1`, which the worker sets for
# the story's finishing run (S296's grader's pattern).

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: the package keeps fixtures/savant-stance-2026.html (vizData, at most STANCE_RECORDING_MAX_BYTES = 192 KB) and names the minSwings=1 query; fixtures/savant-stances.json holds every batter of game 823823, a left-handed row and both rows of a switch hitter, its row count the named STANCE_RECORDING_ROWS; bundled.ts bundles it; SAVANT-DATA gives the full page's rows and batters (at least 600) and each kept id with why; tests 'S234 AC 1' pass (BT's and the package's)"
check 2 "AC 2: the package parses vizData by field name with zod (STANCE_SKIPPED_ROWS_MAX_SHARE, the *_scaled fields left out) and its tests 'S234 AC 2' pass; no non-test file in BT reads vizData"
check 3 "AC 3: packages/domain/src/batting-stance.ts exports battingStanceInPlateFrame and STANCE_HIP_CHECK_MAX_IN = 8; SAVANT-DATA's hip check over the full page has mean at most 3 in and maximum at most 8 in; tests 'S234 AC 3' pass"
check 4 "AC 4: MlbStatsClient.fetchSavantBattingStances and SavantReads.fetchBattingStances; FixtureClient, HttpMlbStatsClient (through composedSavant), overlayMlbClient, the stub, the fake package and the test doubles implement it; REQUEST_METHODS has its row; one migration creating savant_stances (primary key season, person_id, side) and savant_stance_syncs; Postgres and in-memory repositories under one contract, seasonsWithRows by a recursive skip-scan (no DISTINCT season); tests 'S234 AC 4' pass"
check 5 "AC 5: the stance step runs in worker.ts's player-ids job after syncPlayerRegister; SAVANT_STANCE_SYNC_INTERVAL_MS is seven days; REGISTER_RETRY_MS and REFUSAL_STATUSES reused; the classification manifest labels both adapters none and both tables; COPY_RULES gives both tables neverCopied, NEVER_COPIED_WHY and baseball-copy.test.ts name them; seed.ts stores the recording; tests 'S234 AC 5' pass"
check 6 "AC 6: GET /api/v1/players/stances in the routes, ApiRoutes, the OpenAPI spec and web/src/api/generated/; it calls parsePersonIds and PLAYER_DAILY_FIGURES_CACHE_CONTROL; pnpm api:breaking exits 0; tests 'S234 AC 6' pass"
check 7 "AC 7: SAVANT_STANCE_SYNC_INTERVAL_MS, STANCE_RECORDING_MAX_BYTES and STANCE_SKIPPED_ROWS_MAX_SHARE, and S233's servedSeason, parsePersonIds and PLAYER_DAILY_FIGURES_CACHE_CONTROL, have exactly one definition each in non-test files under packages/ and functions/src/"
check 8 "AC 8: docs/v3/SAVANT-DATA.md's stance section gives the minSwings=1 URL, says it is a season average and never per pitch, gives the coordinate mapping, and quotes the owner's 2026-11-27 go-ahead, the 2026-11-28 stance answer and the 2026-11-28 question and answer on this pull"
check 9 "AC 9: S234's Status is done: its snapshot records done"
check 10 "S234 changed no file outside its fence (its /goal path list, plus creating scripts/verify-S234.sh and changelog.d/S234.md) and nothing under scripts/ or the top-level test/ but creating scripts/verify-S234.sh"

# The commit S234's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=5d9e0e9bfc4a511ddc0cea2bcc00077e1ab06cd8

TMP="$(mktemp -d /tmp/verify-S234.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT

MAIN="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
PKG="${BT_SAVANT_DIR:-$(dirname "$MAIN")/baseball-theater-savant}"
has_pkg=""
[ -f "$PKG/package.json" ] && grep -qF '"name": "@bt/savant"' "$PKG/package.json" && has_pkg=1

DOMAIN=packages/domain/src
PORTS=packages/ports/src
STANCE="$DOMAIN/batting-stance.ts"
SD=docs/v3/SAVANT-DATA.md
FIX=fixtures/savant-stances.json
MIG=functions/src/adapters/postgres/migrations
REC=savant-stance-2026.html

# Each unit's S234 tests run once (every test file under <unit>/src naming "S234 AC", no workerd files, filtered to the
# tests carrying it); run_tagged then reads that run's results.
run_unit() {
	local dir="$1" files out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	files="$(cd "$dir" && grep -rlF --include='*.test.ts' --include='*.test.tsx' -- "S234 AC" src 2>/dev/null | grep -v '\.workerd\.test\.ts$')"
	[ -z "$files" ] && return
	# shellcheck disable=SC2086
	(cd "$dir" && pnpm exec vitest run $files -t "S234 AC" --coverage.enabled=false --reporter=json --outputFile="$out.json" >"$out.log" 2>&1) || true
}

# run_tagged <check> <unit dir> <tag> — fails unless that unit's run holds a test named <tag> and every such test passed.
run_tagged() {
	local id="$1" dir="$2" tag="$3" out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	if [ ! -f "$out.json" ]; then
		bad "$id" "$dir ran no S234 test:"; tail -10 "$out.log" 2>/dev/null | sed 's/^/        /'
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

# defs <name> — the non-test definitions of <name> under packages/ and functions/src/.
defs() {
	grep -rnE "(const|function) $1\b" packages functions/src --include='*.ts' --include='*.tsx' 2>/dev/null \
		| grep -vE '\.test\.tsx?:|/node_modules/|/dist/|/coverage/'
}

run_unit packages/domain &
run_unit functions &
wait

# The package's tests run once, against this tree (ADR-031 rule 10: they read BT's code and files from BT_PUBLIC_DIR).
pkg_ok=""
if [ -n "$has_pkg" ]; then
	pub="$PWD"
	(cd "$PKG" && BT_PUBLIC_DIR="$pub" pnpm test >"$TMP/pkg-test.log" 2>&1) && pkg_ok=1
else
	echo "SKIPPED: private package tests (no package)"
fi
# pkg_tagged <check> <tag> — the package holds a test named <tag> and its test command passed.
pkg_tagged() {
	local id="$1" tag="$2"
	if [ -z "$has_pkg" ]; then
		[ "${BT_SAVANT_REQUIRE_PACKAGE:-}" = "1" ] && bad "$id" "BT_SAVANT_REQUIRE_PACKAGE=1 and no package at $PKG"
		return
	fi
	grep -rqF -- "$tag" "$PKG/test" 2>/dev/null || bad "$id" "the package holds no test named '$tag'"
	[ -n "$pkg_ok" ] || bad "$id" "the package's test command failed: $(tail -5 "$TMP/pkg-test.log" | tr '\n' ' ')"
}

# The stance section of SAVANT-DATA (a heading naming the batting stance).
sec="$(awk '/^##+ .*[Bb]atting stance/{f=1; print; next} f && /^## /{f=0} f' "$SD" 2>/dev/null)"

# --- Check 1: AC 1: recorded once, every batter, trimmed by rule ---
if [ -n "$has_pkg" ]; then
	r="$PKG/fixtures/$REC"
	if [ -f "$r" ]; then
		size="$(wc -c <"$r" | tr -d ' ')"
		[ "$size" -le $((192 * 1024)) ] || bad 1 "$REC is $size bytes, over 192 KB"
		grep -qF 'vizData' "$r" || bad 1 "$REC holds no vizData"
	else
		bad 1 "the package has no fixtures/$REC"
	fi
	grep -rqF 'minSwings=1' "$PKG/src" || bad 1 "the package's source names no minSwings=1 query"
fi
pkg_tagged 1 "S234 AC 1"
h="$(git ls-files fixtures | grep -iE 'savant-stance.*\.html$|batting-stance')"
[ -z "$h" ] || bad 1 "Savant's stance page is in this repository's fixtures/: $h"
defs STANCE_RECORDING_MAX_BYTES | grep -qE '= 192 \* 1024;' || bad 1 "STANCE_RECORDING_MAX_BYTES is not 192 * 1024"
rows_const="$(defs STANCE_RECORDING_ROWS | grep -oE '= [0-9]+;' | grep -oE '[0-9]+' | head -1)"
[ -n "$rows_const" ] || bad 1 "no named constant STANCE_RECORDING_ROWS"
if [ -f "$FIX" ]; then
	node -e '
		const fs = require("node:fs");
		const rows = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
		const plays = JSON.parse(fs.readFileSync("fixtures/plays-823823.json", "utf8"));
		const want = Number(process.argv[2]);
		const out = [];
		if (!Array.isArray(rows)) { console.log("not an array"); process.exit(1); }
		if (rows.length !== want) out.push(`${rows.length} rows, STANCE_RECORDING_ROWS says ${want}`);
		const sides = new Map();
		for (const r of rows) { const s = sides.get(r.personId) ?? new Set(); s.add(r.side); sides.set(r.personId, s); }
		const missing = [...new Set(plays.map((a) => a.matchup.batter.id))].filter((id) => !sides.has(id));
		if (missing.length) out.push(`batters of 823823 missing: ${missing.join(" ")}`);
		if (!rows.some((r) => r.side === "L")) out.push("no left-handed row");
		if (![...sides.values()].some((s) => s.has("L") && s.has("R"))) out.push("no switch hitter with both rows");
		if (out.length) { console.log(out.join("; ")); process.exit(1); }
	' "$FIX" "${rows_const:-0}" >"$TMP/fix.log" 2>&1 || bad 1 "$FIX: $(cat "$TMP/fix.log")"
else
	bad 1 "no $FIX"
fi
grep -qF 'savant-stances.json' functions/src/adapters/fixtures/bundled.ts 2>/dev/null || bad 1 "bundled.ts does not bundle savant-stances.json"
if [ -z "$sec" ]; then
	bad 1 "$SD has no batting stance section"
else
	counts="$(grep -oE '[0-9][0-9,]* rows for [0-9][0-9,]* batters' <<<"$sec" | head -1 | tr -d ',')"
	nb="$(grep -oE 'for [0-9]+ batters' <<<"$counts" | grep -oE '[0-9]+')"
	[ -n "$nb" ] && [ "$nb" -ge 600 ] || bad 1 "the stance section gives no full-page count '<n> rows for <m> batters' with m at least 600"
	for w in widest narrowest 'most open' 'most closed' deepest shallowest nearest farthest left-handed switch 823823; do
		grep -qiF -- "$w" <<<"$sec" || bad 1 "the stance section does not say which kept id is the '$w' one"
	done
	if [ -f "$FIX" ]; then
		for id in $(node -e 'console.log([...new Set(JSON.parse(require("node:fs").readFileSync(process.argv[1], "utf8")).map((r) => r.personId))].join(" "))' "$FIX" 2>/dev/null); do
			grep -qF -- "$id" <<<"$sec" || bad 1 "the stance section does not list kept id $id"
		done
	fi
fi
run_tagged 1 functions "S234 AC 1"

# --- Check 2: AC 2: read without an HTML parser's guesswork ---
if [ -n "$has_pkg" ]; then
	grep -rqF 'vizData' "$PKG/src" || bad 2 "the package's source does not read vizData"
	grep -rlF 'vizData' "$PKG/src" | xargs grep -lqE 'from "zod"' || bad 2 "the package's vizData reader does not parse with zod"
	grep -rlF 'vizData' "$PKG/src" | xargs grep -lqE '_scaled' || bad 2 "the package's vizData reader does not say the *_scaled fields are left out"
	g="$(grep -rnE '(^|[^.A-Za-z0-9_$])fetch\(' "$PKG/src" --include='*.ts' 2>/dev/null)"
	[ -z "$g" ] || bad 2 "the package's source calls a global fetch(: $(head -3 <<<"$g" | tr '\n' ' ')"
fi
pkg_tagged 2 "S234 AC 2"
defs STANCE_SKIPPED_ROWS_MAX_SHARE | grep -qE '= 0\.1;' || bad 2 "STANCE_SKIPPED_ROWS_MAX_SHARE is not 0.1"
h="$(grep -rlF 'vizData' functions/src packages web/src --include='*.ts' --include='*.tsx' 2>/dev/null | grep -vE '\.test\.tsx?$' | xargs grep -lE 'vizData\s*=|JSON\.parse|match\(' 2>/dev/null)"
[ -z "$h" ] || bad 2 "BT's own non-test code reads vizData: $(tr '\n' ' ' <<<"$h")"

# --- Check 3: AC 3: in BT's coordinates, one function ---
if [ -f "$STANCE" ]; then
	grep -qE 'export function battingStanceInPlateFrame\(' "$STANCE" || bad 3 "$STANCE exports no battingStanceInPlateFrame"
	grep -qE 'export const STANCE_HIP_CHECK_MAX_IN = 8;' "$STANCE" || bad 3 "$STANCE has no STANCE_HIP_CHECK_MAX_IN = 8"
	grep -qE '8\.5' "$STANCE" && grep -qE '\b17\b' "$STANCE" || bad 3 "$STANCE does not map the hips with 8.5 and 17 (AC 3's mapping)"
	grep -qiE 'moment' "$STANCE" || bad 3 "$STANCE's comment does not say what moments 1 and 2 are"
else
	bad 3 "no $STANCE"
fi
hip="$(grep -E 'Hip check' <<<"$sec" | head -1)"
mean="$(grep -oE 'mean [0-9]+(\.[0-9]+)? in' <<<"$hip" | grep -oE '[0-9]+(\.[0-9]+)?' | head -1)"
max="$(grep -oE 'maximum [0-9]+(\.[0-9]+)? in' <<<"$hip" | grep -oE '[0-9]+(\.[0-9]+)?' | head -1)"
if [ -z "$mean" ] || [ -z "$max" ]; then
	bad 3 "the stance section has no 'Hip check' line giving 'mean <x> in' and 'maximum <y> in'"
else
	node -e 'process.exit(Number(process.argv[1]) <= 3 ? 0 : 1)' "$mean" || bad 3 "the hip check's mean, $mean in, is over 3 in (the story stops, rule 10)"
	node -e 'process.exit(Number(process.argv[1]) <= 8 ? 0 : 1)' "$max" || bad 3 "the hip check's maximum, $max in, is over STANCE_HIP_CHECK_MAX_IN, 8 in (the story stops, rule 10)"
fi
run_tagged 3 packages/domain "S234 AC 3"

# --- Check 4: AC 4: one port method, every client, one table ---
grep -qE 'fetchSavantBattingStances\(' "$PORTS"/*.ts 2>/dev/null || bad 4 "MlbStatsClient has no fetchSavantBattingStances"
grep -qE 'fetchBattingStances\(' "$PORTS/savant.ts" 2>/dev/null || bad 4 "SavantReads has no fetchBattingStances"
grep -qE 'export interface SavantStanceRepository\b' "$PORTS"/*.ts 2>/dev/null || bad 4 "packages/ports has no SavantStanceRepository"
for f in functions/src/adapters/fixtures/fixture-client.ts functions/src/adapters/http/mlb.ts functions/src/adapters/overlay-mlb.ts functions/src/test/fake-savant.ts functions/src/services/recorder.test.ts functions/src/services/tick-ingest.test.ts; do
	grep -qE 'fetch(Savant)?BattingStances' "$f" 2>/dev/null || bad 4 "$f does not implement the stance read"
done
grep -qE 'fetchBattingStances' functions/src/adapters/savant/stub/index.ts || bad 4 "the stub does not answer fetchBattingStances"
grep -qF 'savant-stances.json' functions/src/test/fake-savant.ts || bad 4 "the fake package does not answer from savant-stances.json"
grep -qE '^\s*fetchSavantBattingStances: ' functions/src/test/mlb-request-table.ts || bad 4 "REQUEST_METHODS has no fetchSavantBattingStances row"
grep -rqE 'class PostgresSavantStanceRepository' functions/src/adapters/postgres/ || bad 4 "no PostgresSavantStanceRepository"
grep -rqE 'class InMemorySavantStanceRepository' functions/src/adapters/memory/ || bad 4 "no InMemorySavantStanceRepository"
new_migs="$(story_own_diff S234 "$BASE" --name-only --diff-filter=A -- "$MIG"/*.sql; git ls-files --others --exclude-standard -- "$MIG"/*.sql)"
new_migs="$(sort -u <<<"$new_migs" | grep -v '^$')"
[ "$(grep -c . <<<"$new_migs")" = "1" ] || bad 4 "S234 adds $(grep -c . <<<"$new_migs") migrations (want one): $(tr '\n' ' ' <<<"$new_migs")"
m="$(cat $new_migs 2>/dev/null)"
for t in savant_stances savant_stance_syncs; do
	grep -qE "CREATE TABLE \"$t\"" <<<"$m" || bad 4 "the migration does not create $t"
done
grep -qE 'PRIMARY KEY\("season","person_id","side"\)|"savant_stances_season_person_id_side_pk" PRIMARY KEY\("season","person_id","side"\)' <<<"$m" || bad 4 "savant_stances' primary key is not (season, person_id, side)"
ss="$(awk '/CREATE TABLE "savant_stance_syncs"/,/\);/' <<<"$m")"
for col in season content_hash synced_at tried_at claimed_at; do
	grep -qF "\"$col\"" <<<"$ss" || bad 4 "savant_stance_syncs lacks $col"
done
grep -qF '"fetched_at"' <<<"$(awk '/CREATE TABLE "savant_stances"/,/\);/' <<<"$m")" || bad 4 "savant_stances lacks fetched_at"
PGREPO="$(grep -rlE 'class PostgresSavantStanceRepository' functions/src/adapters/postgres/ 2>/dev/null | head -1)"
if [ -n "$PGREPO" ]; then
	grep -qiE 'WITH RECURSIVE' "$PGREPO" || bad 4 "$PGREPO answers seasonsWithRows with no recursive skip-scan"
	grep -qiE 'DISTINCT[[:space:]]+(\(?"?season)' "$PGREPO" && bad 4 "$PGREPO uses SELECT DISTINCT season"
	grep -qE 'PERSON_ID_MAX' "$PGREPO" || bad 4 "$PGREPO does not leave out ids above PERSON_ID_MAX"
fi
grep -rqlE 'S234 AC 4' functions/src/adapters/repository-contract.ts 2>/dev/null || bad 4 "the shared repository contract has no 'S234 AC 4' case"
run_tagged 4 functions "S234 AC 4"

# --- Check 5: AC 5: once a week, with the Chadwick register ---
W=functions/src/worker.ts
job="$(awk '/syncPlayerRegister\(\{/{f=1} f; f && /job: "player-ids"/{exit}' "$W")"
[ -n "$job" ] || bad 5 "worker.ts has no player-ids job calling syncPlayerRegister"
pid="$(awk '/inDatabaseScope\(env\.HYPERDRIVE, \(\) => syncPlayerRegister/{f=1} f; f && /job: "player-ids"/{exit}' "$W")"
grep -qE 'syncSavantStances' <<<"$pid" || bad 5 "the stance step (syncSavantStances) does not run inside the player-ids job's scope"
grep -qE 'job: "savant-stances"|job: "stances"' "$W" && bad 5 "worker.ts logs a job of the stance step's own"
SVC=functions/src/services/savant-stances.ts
if [ -f "$SVC" ]; then
	grep -qE 'export (async )?function syncSavantStances\(' "$SVC" || bad 5 "$SVC exports no syncSavantStances"
	grep -qE 'REGISTER_RETRY_MS' "$SVC" || bad 5 "$SVC does not reuse REGISTER_RETRY_MS"
	grep -qE 'REFUSAL_STATUSES' "$SVC" || bad 5 "$SVC does not read REFUSAL_STATUSES"
	grep -qE 'mlbToday|America/New_York' "$SVC" || bad 5 "$SVC does not ask for mlbToday's year"
else
	bad 5 "no $SVC"
fi
defs SAVANT_STANCE_SYNC_INTERVAL_MS | grep -qE '= 7 \* (DAY_MS|24 \* (HOUR_MS|60 \* 60 \* 1000))' || bad 5 "SAVANT_STANCE_SYNC_INTERVAL_MS is not seven days"
CLS=functions/src/services/data-classification.ts
for k in InMemorySavantStanceRepository PostgresSavantStanceRepository savant_stances savant_stance_syncs; do
	grep -qE "^\s*$k: \{" "$CLS" || bad 5 "$CLS does not label $k"
	awk -v k="$k" '$0 ~ "^[[:space:]]*" k ": [{]" {f=1} f && /kind:/ {print; exit}' "$CLS" | grep -qF 'kind: "none"' || bad 5 "$CLS does not label $k kind \"none\""
done
COPY=functions/src/services/baseball-copy.ts
for t in savant_stances savant_stance_syncs; do
	grep -qE "^\s*$t: \"neverCopied\"," "$COPY" || bad 5 "COPY_RULES does not give $t neverCopied"
	awk '/export const NEVER_COPIED_WHY/,/;$/' "$COPY" | grep -qF "$t" || bad 5 "NEVER_COPIED_WHY does not name $t"
	grep -qF "$t" functions/src/services/baseball-copy.test.ts || bad 5 "baseball-copy.test.ts does not list $t"
done
grep -qE 'Stance|stance' functions/src/services/seed.ts || bad 5 "seed.ts does not store the stance recording"
grep -qF 'S234 AC 5' functions/src/services/seed.test.ts 2>/dev/null || bad 5 "seed.test.ts has no 'S234 AC 5' test"
run_tagged 5 functions "S234 AC 5"

# --- Check 6: AC 6: served ---
route="$(awk '/route: "GET \/api\/v1\/players\/stances"/,/^\t\},/' functions/src/handlers/api.ts)"
if [ -z "$route" ]; then
	bad 6 "api.ts has no GET /api/v1/players/stances route"
else
	grep -qE 'parsePersonIds\(' <<<"$route" || bad 6 "the stances route does not call parsePersonIds"
	grep -qE 'PLAYER_DAILY_FIGURES_CACHE_CONTROL' <<<"$route" || bad 6 "the stances route is not cached through PLAYER_DAILY_FIGURES_CACHE_CONTROL"
	grep -qE 'servedSeason\(' <<<"$route" || grep -qE 'servedSeason\(' functions/src/services/savant-stances.ts 2>/dev/null || bad 6 "the stances route does not pick its season with servedSeason"
fi
grep -qF '"GET /api/v1/players/stances"' "$DOMAIN/api-routes.ts" || bad 6 "ApiRoutes has no GET /api/v1/players/stances"
grep -qF '"/api/v1/players/stances"' openapi/bt-api.v1.json || bad 6 "the OpenAPI spec has no /api/v1/players/stances"
grep -qF '/api/v1/players/stances' web/src/api/generated/bt-api.v1.ts 2>/dev/null || bad 6 "web/src/api/generated/ is not regenerated with /api/v1/players/stances"
pnpm -s api:breaking >"$TMP/b.log" 2>&1 || { bad 6 "pnpm api:breaking failed:"; tail -8 "$TMP/b.log" | sed 's/^/        /'; }
run_tagged 6 functions "S234 AC 6"

# --- Check 7: AC 7: defined once ---
for n in SAVANT_STANCE_SYNC_INTERVAL_MS STANCE_RECORDING_MAX_BYTES STANCE_SKIPPED_ROWS_MAX_SHARE servedSeason parsePersonIds PLAYER_DAILY_FIGURES_CACHE_CONTROL; do
	c="$(defs "$n" | grep -c .)"
	[ "$c" = "1" ] || bad 7 "$n has $c definitions (want 1)"
done

# --- Check 8: AC 8: recorded in SAVANT-DATA ---
if [ -n "$sec" ]; then
	grep -qE 'baseballsavant\.mlb\.com/visuals/batting-stance\?[^ )`]*minSwings=1' <<<"$sec" || bad 8 "the stance section does not give the page's URL with minSwings=1"
	grep -qiE 'season average' <<<"$sec" && grep -qiE 'never per pitch|not per pitch|none per pitch' <<<"$sec" || bad 8 "the stance section does not say it is a season average and never per pitch"
	grep -qF '8.5' <<<"$sec" && grep -qE '\(17 ' <<<"$sec" || bad 8 "the stance section does not give the coordinate mapping"
	grep -qF 'go ahead with the MLB Savant stories' <<<"$sec" || bad 8 "the stance section does not quote the owner's 2026-11-27 go-ahead"
	grep -qF 'Batter position is cool but actually showing the full position would be rad' <<<"$sec" || bad 8 "the stance section does not quote the owner's 2026-11-28 stance answer"
	grep -qF "Does it also cover S234's weekly pull of one Savant page" <<<"$sec" || bad 8 "the stance section does not quote the 2026-11-28 question on this pull"
	grep -qF 'Yes, it covers both (Recommended)' <<<"$sec" || bad 8 "the stance section does not quote the owner's answer 'Yes, it covers both (Recommended)'"
else
	bad 8 "$SD has no batting stance section"
fi

# --- Check 9: Status done ---
[ "$(story_snapshot_status S234)" = "done" ] || bad 9 "S234's snapshot does not record Status done"

# --- Check 10: fence ---
fence='^(fixtures/|packages/mlb-api/src/|packages/domain/|packages/ports/|functions/src/|functions/vitest\.config\.ts$|openapi/|web/src/api/|docs/v3/SAVANT-DATA\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/S234\.md$|scripts/verify-S234\.sh$)'
while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -qE "$fence" <<<"$f" || bad 10 "outside the fence: $f"
done < <(story_own_changed_files S234 "$BASE" .)
git cat-file -e "$BASE:scripts/verify-S234.sh" 2>/dev/null && bad 10 "scripts/verify-S234.sh existed before S234 (it may only be created)"

report "verify-S234"
exit $?
