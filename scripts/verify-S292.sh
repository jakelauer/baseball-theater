#!/usr/bin/env bash
# Grader for story S292 — each pitch counted at the count in force: the stored at-bat keeps MLB's automatic balls and
# strikes, the count walk reads them beside the pitches, nothing else moves, the extractor version rises, and S122's
# backfill gains a re-map option for games already stored. A commit-time proof of this story (S84). Contract: frame note
# 00, "Verify-script contract" (docs/v3/backlog/frame/). No network. No writes outside /tmp. Does its own checking (never
# `pnpm verify`); runs only the story-scoped Vitest tests named below (tagged "S292 AC <n>") and S230's and the
# fixtures' own test files.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: AtBat gains an optional automaticCalls list, mapped in live.ts through one rule (isAutomaticCall), pitches still pitches only; plays-823823.json and game-823823-live.json hold at-bat 2's AB (index 6, strike, 2-3); spec and web types carry it, pnpm api:breaking 0; tests 'S292 AC 1' and the fixtures' regeneration tests pass"
check 2 "AC 2: the count walk reads the pitches and automatic calls together; tests 'S292 AC 2' (the owner's example, the automatic-ball example) pass"
check 3 "AC 3: tests 'S292 AC 3' (every fixture game unchanged with and without automatic calls) pass; S230's test files pass and the story's diff only adds lines to them"
check 4 "AC 4: PLAYER_FACTS_EXTRACTOR_VERSION raised from 3 to 4, its comment naming S292; test 'S292 AC 4' passes"
check 5 "AC 5: the backfill's --remap option (backfill-args.ts, README), a named re-map version constant, the re-map fetching the feed only and writing through ingestGame; tests 'S292 AC 5' pass"
check 6 "AC 6: SAVANT-DATA records the count in force with the owner's question and answer and the re-map's limit in place of the old one; README's backfill section explains --remap"
check 7 "AC 7: twoStrikePitches, countAfter and isAutomaticCall each have exactly one definition in non-test files under packages/ and functions/src/"
check 8 "AC 8: S292's Status is done: its snapshot records done"
check 9 "S292 changed no file outside its fence (plus creating scripts/verify-S292.sh and its own records)"

# The commit S292's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=67f20c0021899bd4aa1da3680b444c3bba69aba9

TMP="$(mktemp -d /tmp/verify-S292.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
DOMAIN=packages/domain/src
PTF="$DOMAIN/pitch-type-facts.ts"
LIVE=functions/src/mappers/live.ts
BACKFILL=functions/src/services/backfill.ts
ARGS=functions/src/scripts/backfill-args.ts

# Each unit's S292 tests run once (every test file under <unit>/src naming "S292 AC", no workerd files).
run_unit() {
	local dir="$1" files out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	files="$(cd "$dir" && grep -rlF --include='*.test.ts' -- "S292 AC" src 2>/dev/null | grep -v '\.workerd\.test\.ts$' | sort -u)"
	[ -z "$files" ] && return
	# shellcheck disable=SC2086
	(cd "$dir" && pnpm exec vitest run $files -t "S292 AC" --coverage.enabled=false --reporter=json --outputFile="$out.json" >"$out.log" 2>&1) || true
}

# run_whole <name> <unit dir> <files...> — runs the named files whole; their results land in $TMP/<name>.json.
run_whole() {
	local name="$1" dir="$2"
	shift 2
	(cd "$dir" && pnpm exec vitest run "$@" --coverage.enabled=false --reporter=json --outputFile="$TMP/$name.json" >"$TMP/$name.log" 2>&1) || true
}

# run_tagged <check> <unit dir> <tag> — fails unless that unit's run holds a test named <tag> and every such test passed.
run_tagged() {
	local id="$1" dir="$2" tag="$3" out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	if [ ! -f "$out.json" ]; then
		bad "$id" "$dir ran no S292 test:"; tail -10 "$out.log" 2>/dev/null | sed 's/^/        /'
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

# all_passed <check> <name> — fails unless the whole-file run <name> ran tests and every one passed.
all_passed() {
	local id="$1" name="$2"
	if [ ! -f "$TMP/$name.json" ]; then
		bad "$id" "$name did not run:"; tail -10 "$TMP/$name.log" 2>/dev/null | sed 's/^/        /'
		return
	fi
	node -e '
		const r = require(process.argv[1]);
		const tests = r.testResults.flatMap((f) => f.assertionResults);
		const failed = tests.filter((t) => t.status !== "passed");
		if (tests.length === 0 || r.numFailedTestSuites > 0) { console.log("no tests ran, or a file failed to load"); process.exit(1); }
		if (failed.length) { console.log(failed.slice(0, 5).map((t) => t.title + ": " + t.status).join("; ")); process.exit(1); }
	' "$TMP/$name.json" >"$TMP/all.log" 2>&1 || bad "$id" "$name: $(cat "$TMP/all.log")"
}

run_unit packages/domain &
run_unit functions &
run_whole s230-domain packages/domain src/pitch-type-facts.test.ts &
run_whole s230-functions functions src/services/pitch-type-results.test.ts &
run_whole fixtures functions src/services/fixture-823823.test.ts src/services/live-fixture.test.ts &
wait

# defs <name> — the non-test definitions of <name> under packages/ and functions/src/.
defs() {
	grep -rnE "(const|function) $1\b" packages functions/src --include='*.ts' --include='*.tsx' 2>/dev/null \
		| grep -vE '\.test\.tsx?:|/node_modules/|/dist/|/coverage/'
}

# at_bat_2 <fixture> — at-bat 2's automatic calls in a fixture holding plays (an array of at-bats, or a game with plays).
at_bat_2() {
	node -e '
		const f = require(require("path").resolve(process.argv[1]));
		const plays = Array.isArray(f) ? f : f.plays;
		const ab = plays.find((p) => p.about.atBatIndex === 2);
		console.log(JSON.stringify({ calls: ab?.automaticCalls ?? null, pitches: ab?.pitches.length ?? null }));
	' "$1" 2>/dev/null
}

# --- Check 1: AC 1: the stored at-bat keeps its automatic calls ---
atbat="$(awk '/^export type AtBat = \{/,/^\};/' "$DOMAIN/plays.ts")"
grep -qE '^\s*automaticCalls\?: [A-Za-z]+\[\];' <<<"$atbat" || bad 1 "AtBat has no optional automaticCalls list"
grep -qE '^export type AutomaticCall = \{' "$DOMAIN/plays.ts" || bad 1 "plays.ts exports no AutomaticCall type"
ac="$(awk '/^export type AutomaticCall = \{/,/^\};/' "$DOMAIN/plays.ts")"
for f in index call description kind count; do
	grep -qE "^\s*$f: " <<<"$ac" || bad 1 "AutomaticCall carries no $f"
done
grep -qE '"ball" \| "strike"|"strike" \| "ball"' <<<"$ac" || bad 1 "AutomaticCall does not say whether it is a ball or a strike"
grep -qE 'function isAutomaticCall\(' "$LIVE" || bad 1 "$LIVE decides automatic calls in no isAutomaticCall"
grep -qF 'automaticCalls' "$LIVE" || bad 1 "$LIVE maps no automaticCalls"
# Read with whitespace removed, so a reformatted line still matches: `pitches` is the pitch events alone, each mapped by
# mapPitchEvent (any parameter name, with or without a type).
node -e '
	const src = require("fs").readFileSync(process.argv[1], "utf8").replace(/\s+/g, "");
	process.exit(/pitches:play\.playEvents\.filter\(\(?([A-Za-z_$][\w$]*)(?::[A-Za-z_$][\w$.]*)?\)?=>\1\.isPitch\)\.map\(mapPitchEvent\)/.test(src) ? 0 : 1);
' "$LIVE" || bad 1 "pitches are no longer mapped from pitches only"
for fx in fixtures/plays-823823.json fixtures/game-823823-live.json; do
	got="$(at_bat_2 "$fx")"
	node -e '
		const g = JSON.parse(process.argv[1]);
		const c = g.calls;
		if (!Array.isArray(c) || c.length !== 1) { console.log("at-bat 2 holds no single automatic call: " + process.argv[1]); process.exit(1); }
		const a = c[0];
		if (a.index !== 6 || a.call !== "AB" || a.kind !== "strike" || a.count?.balls !== 2 || a.count?.strikes !== 3) { console.log("at-bat 2 call is not AB index 6, strike, 2-3: " + JSON.stringify(a)); process.exit(1); }
		if (g.pitches !== 4) { console.log("at-bat 2 does not keep its four pitches"); process.exit(1); }
	' "$got" >"$TMP/fx.log" 2>&1 || bad 1 "$fx: $(cat "$TMP/fx.log")"
done
SPEC=openapi/bt-api.v1.json
node -e '
	const spec = require(require("path").resolve(process.argv[1]));
	const ab = spec.components?.schemas?.AtBat;
	if (!ab?.properties?.automaticCalls) { console.log("the spec'"'"'s AtBat has no automaticCalls"); process.exit(1); }
	if ((ab.required ?? []).includes("automaticCalls")) { console.log("automaticCalls is required in the spec"); process.exit(1); }
' "$SPEC" >"$TMP/spec.log" 2>&1 || bad 1 "$(cat "$TMP/spec.log")"
grep -qF 'automaticCalls' web/src/api/generated/bt-api.v1.ts 2>/dev/null || bad 1 "web/src/api/generated/ is not regenerated with automaticCalls"
pnpm -s api:breaking >"$TMP/b.log" 2>&1 || { bad 1 "pnpm api:breaking failed:"; tail -8 "$TMP/b.log" | sed 's/^/        /'; }
run_tagged 1 functions "S292 AC 1"
all_passed 1 fixtures

# --- Check 2: AC 2: each pitch at the count in force ---
tsp="$(awk '/^(export )?function twoStrikePitches\(/,/^\}$/' "$PTF")"
[ -n "$tsp" ] || bad 2 "$PTF has no twoStrikePitches"
grep -qF 'automaticCalls' <<<"$tsp" || bad 2 "twoStrikePitches does not read the at-bat's automatic calls"
grep -qF 'countAfter(' <<<"$tsp" || bad 2 "twoStrikePitches does not check each event through countAfter"
run_tagged 2 packages/domain "S292 AC 2"

# --- Check 3: AC 3: nothing else moves ---
run_tagged 3 functions "S292 AC 3"
all_passed 3 s230-domain
all_passed 3 s230-functions
# story_own_diff always returns 0, so a failed read shows only as git's `fatal:`/`error:` on stderr or an empty diff; S292
# adds tests to both files (AC 2, AC 3), so an empty diff means the read failed, and the check fails rather than pass.
for f in packages/domain/src/pitch-type-facts.test.ts functions/src/services/pitch-type-results.test.ts; do
	own="$(story_own_diff S292 "$BASE" -- "$f" 2>"$TMP/own.err")"
	if grep -qE '^(fatal|error):' "$TMP/own.err" || [ -z "$own" ]; then
		bad 3 "could not read S292's own diff of $f: $(head -2 "$TMP/own.err" | tr '\n' ' ')"
		continue
	fi
	removed="$(grep -E '^-' <<<"$own" | grep -vE '^--- ')"
	[ -n "$removed" ] && bad 3 "S292's diff deletes or changes lines of $f: $(head -3 <<<"$removed" | tr '\n' ' ')"
done

# --- Check 4: AC 4: stored facts re-extracted ---
pf="$DOMAIN/player-facts.ts"
grep -qE '^export const PLAYER_FACTS_EXTRACTOR_VERSION = 4;' "$pf" || bad 4 "PLAYER_FACTS_EXTRACTOR_VERSION is not raised to 4"
# Captured first, then tested (checklist item 38: a `grep -q` ending a pipe under pipefail can fail at random).
pfc="$(awk '/^\/\*\*/{c=""} {c=c $0 "\n"} /^export const PLAYER_FACTS_EXTRACTOR_VERSION/{print c; exit}' "$pf")"
grep -qF 'S292' <<<"$pfc" || bad 4 "PLAYER_FACTS_EXTRACTOR_VERSION's comment does not name S292"
run_tagged 4 functions "S292 AC 4"

# --- Check 5: AC 5: older kept games re-mapped through the backfill ---
grep -qF -- '--remap' "$ARGS" || bad 5 "$ARGS reads no --remap"
grep -qE 'remap: boolean' "$ARGS" || bad 5 "BackfillArgs carries no remap"
grep -qE 'export const BACKFILL_REMAP_VERSION = [0-9]+;' "$BACKFILL" || bad 5 "$BACKFILL names no BACKFILL_REMAP_VERSION constant"
remap_fn="$(awk '/^async function remapGame\(/,/^\}$/' "$BACKFILL")"
if [ -z "$remap_fn" ]; then
	bad 5 "$BACKFILL has no remapGame"
else
	grep -qF 'fetchGameFeed(' <<<"$remap_fn" || bad 5 "remapGame does not fetch the live feed"
	grep -qE 'fetchGameEditorial|fetchPlayMetrics|fetchGameGraphContent|askGameUniforms|askGameRuleSettings|withAskedPlayerOfTheGame' <<<"$remap_fn" && bad 5 "remapGame asks an extra source"
	grep -qE 'assembleGame\(|keepStoredExtras\(' <<<"$remap_fn" && bad 5 "remapGame goes through assembleGame or keepStoredExtras alone"
fi
grep -qE 'ingestGame\(' "$BACKFILL" || bad 5 "the backfill does not write through ingestGame"
grep -qE '\.(upsert|upsertMany)\(' "$BACKFILL" && bad 5 "the backfill writes a game by a second store path"
run_tagged 5 functions "S292 AC 5"

# --- Check 6: AC 6: recorded ---
SD=docs/v3/SAVANT-DATA.md
grep -qF 'All pitches should be counted as thrown at the count that is actually active at the time in the game.' "$SD" || bad 6 "$SD does not quote the owner's answer"
grep -qF 'Should BT work out each pitch' "$SD" || bad 6 "$SD does not quote the owner's question"
grep -qF 'An automatic strike between two pitches can hide a two-strike pitch' "$SD" && bad 6 "$SD keeps the old known-limit sentence"
grep -qF -- '--remap' "$SD" || bad 6 "$SD does not name the re-map that reaches games stored before S292"
readme="$(awk '/^### Every game since 1901 \(backfill\)/{f=1; print; next} /^##/{f=0} f' README.md)"
grep -qF -- '--remap' <<<"$readme" || bad 6 "README's backfill section does not explain --remap"
grep -qiE 'extras|highlights' <<<"$(grep -F -- 'remap' <<<"$readme")" || bad 6 "README's re-map text does not say it keeps the stored extras"
grep -qiE 'resum' <<<"$(grep -iF -- 're-map' <<<"$readme")" || bad 6 "README's re-map text does not say how it resumes"

# --- Check 7: defined once ---
for n in twoStrikePitches countAfter isAutomaticCall; do
	c="$(defs "$n" | grep -c .)"
	[ "$c" = "1" ] || bad 7 "$n has $c definitions (want 1)"
done

# --- Check 8: Status done ---
[ "$(story_snapshot_status S292)" = "done" ] || bad 8 "S292's snapshot does not record Status done"

# --- Check 9: fence ---
fence='^(packages/domain/|functions/src/|functions/vitest\.config\.ts$|fixtures/plays-823823\.json$|fixtures/game-823823-live\.json$|openapi/|web/src/api/|docs/v3/SAVANT-DATA\.md$|README\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/S292\.md$|scripts/verify-S292\.sh$)'
# Captured first (a process substitution's failure is never seen): a failed read or an empty list fails the check.
changed="$(story_own_changed_files S292 "$BASE" . 2>"$TMP/own.err")"
if grep -qE '^(fatal|error):' "$TMP/own.err" || [ -z "$changed" ]; then
	bad 9 "could not read S292's changed files: $(head -2 "$TMP/own.err" | tr '\n' ' ')"
fi
while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -qE "$fence" <<<"$f" || bad 9 "outside the fence: $f"
done <<<"$changed"
own_added="$(story_own_diff S292 "$BASE" --name-status --diff-filter=A -- scripts/verify-S292.sh)"
[ -n "$own_added" ] || [ -n "$(git ls-files --others --exclude-standard -- scripts/verify-S292.sh)" ] || bad 9 "scripts/verify-S292.sh was not created by S292"

report "verify-S292"
exit $?
