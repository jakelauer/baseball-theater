#!/usr/bin/env bash
# Grader for story S296 — the code that asks Baseball Savant and reads its answers moves to the private repository
# `jakelauer/baseball-theater-savant` as a package BT composes through one adapter, with a stub in this repository so a
# public checkout installs, runs and verifies without it: the owner's answers (AC 1), ADR-031 (AC 2), the package's
# tests (AC 3), the moved code gone from here (AC 4), the one adapter, the stub and the public path (AC 5), law L19
# (AC 6), only `functions` importing it (AC 7), the docs and comments (AC 8), coverage (AC 9), S237's cross-check in
# the private repository (AC 11) and Status (AC 12). A commit-time proof of this story (S84). Contract: frame note 00,
# "Verify-script contract". No network (the temporary worktree installs with `--offline`). No writes outside /tmp.
# Does its own checking (never `pnpm verify`); runs only story-scoped Vitest files and tests tagged "S296 AC <n>".
# Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q`: under pipefail an early-exiting
# grep -q gives the writer SIGPIPE, so a present match could report as missing.
#
# Where the package is (ADR-031): the directory `BT_SAVANT_DIR` names, else `baseball-theater-savant` beside the main
# checkout (outside this tree, worktrees included). Without it, check 3 prints `SKIPPED: private package tests (no
# package)` and passes, unless `BT_SAVANT_REQUIRE_PACKAGE=1`, which the worker sets for the story's finishing run.
#
# AC 1's answers are recorded one per decision as `**Owner answer:** (a) …` to `(e) …`, each naming the question it
# answers ("asked") and quoting the owner (*"…"*). The owner answered (a), (c), (d) and (e) on 2026-12-03 (through
# /pending; the run's owner-answers-20261203b.md, (d) first on S264): (a) *"Fetching and reading move (Recommended)"*,
# (c) *"Yes, go ahead (Recommended)"*, (d) *"Fail the deploy (Recommended)"*, (e) *"Raw moves, figures stay
# (Recommended)"*; check 1 pins those words. (b), ADR-031's acceptance, is asked once the ADR is drafted; check 2
# requires ADR-031's Status line to quote the (b) answer's words.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: S296's text carries **Owner answer:** (a) to (e), each naming its question and quoting the owner ((a) 'Fetching and reading move (Recommended)', (c) 'Yes, go ahead (Recommended)', (d) 'Fail the deploy (Recommended)', (e) 'Raw moves, figures stay (Recommended)', (b) ADR-031's acceptance)"
check 2 "AC 2: docs/v3/ARCHITECTURE.md holds '### ADR-031', its Status line accepted and quoting AC 1(b)'s answer, naming baseball-theater-savant, --frozen-lockfile, ci.yml, deploy.yml, design-capture.yml, copy-baseball-data.yml, preview-cleanup.yml, turbo.json, build-inputs.ts, wrangler.jsonc and the stub"
check 3 "AC 3: with the package at ADR-031's path its test command exits 0, its source calls no global fetch( and it has a README naming its test command and drift scan; without it 'SKIPPED: private package tests (no package)' (a failure under BT_SAVANT_REQUIRE_PACKAGE=1)"
check 4 "AC 4: no non-test file under functions/src/, packages/, web/src/, tools/, e2e/ or scripts/ (graders aside) names baseballsavant.mlb.com/gf, /gf?game_pk, site-core/images/fields, parseSavantGameFeedResponse, mapSavantGameFeed, SavantGameFeedResponse or savantGameFeedUrl; packages/mlb-api/src/savant.ts, functions/src/mappers/savant.ts and the recordings AC 1(e) moves are gone, each deleted in the story's own diff; the projected game file stays"
check 5 "AC 5: exactly one non-test file under functions/src/ imports @bt/savant (the adapter); the stub answers null and says why; the adapter logs which it composed; fixture-823823.test.ts still byte-compares the regenerated game-823823.json and plays-823823.json with the committed files and passes, and the 'S296 AC 5' tests pass; in a temporary worktree without the package, pnpm install --frozen-lockfile exits 0, the link is the stub, @bt/functions typecheck and the S296 tests pass"
check 6 "AC 6: the 'S296 AC 6' tests pass (every request through the fake package carries BT_USER_AGENT); mlb-request-table.ts keeps fetchSavantGameFeed and fetchVenueField rows; user-agent-law.test.ts passes"
check 7 "AC 7: no file under web/, packages/, e2e/ or tools/ imports @bt/savant; no package.json but functions/ (and the root) names it as a dependency; the data-classification manifest labels the adapter; with the package present, a web build names no @bt/savant"
check 8 "AC 8: docs/v3/SAVANT-DATA.md names baseball-theater-savant and ADR-031 for where Savant's requests and readings live; comments:stale against the base lists no symbol in a changed file outside COMMENTS_STILL_TRUE"
check 9 "AC 9: no coverage floor in functions/vitest.config.ts or packages/mlb-api/vitest.config.ts is lowered"
check 11 "AC 11: no file under fixtures/ or functions/src/test/ is or parses Savant's percentile, exit-velocity or bat-tracking files; SAVANT-DATA.md says the cross-check lives in the private repository; with the package present it holds a test named 'S296 AC 11', defines no PERCENTILE_CLOSENESS_TOLERANCE of its own and its README records the five files"
check 12 "AC 12: S296's snapshot records Status done"
check 13 "S296 changed no file outside its fence (its /goal path list, plus creating scripts/verify-S296.sh and changelog.d/S296.md, and the one line of e2e/select-specs.test.ts the owner allowed: functions' @bt dependencies gain @bt/savant) and nothing under scripts/ or the top-level test/ but creating scripts/verify-S296.sh (functions/src/test/ lies inside the fence's functions/src/)"

# The commit S296's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=c819b9ed11e5d8c6901b3802d674302d985ea1dd

# Symbols comments:stale may flag in a file S296 changed, each "<file>:<symbol> <why its comment still holds>".
COMMENTS_STILL_TRUE=()

TMP="$(mktemp -d /tmp/verify-S296.XXXXXX)"
WT="$TMP/public"
cleanup()
{
	[ -d "$WT" ] && git worktree remove --force "$WT" >/dev/null 2>&1
	rm -rf "$TMP"
}
trap cleanup EXIT

MAIN="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
PKG="${BT_SAVANT_DIR:-$(dirname "$MAIN")/baseball-theater-savant}"
PKG_NAME="@bt/savant"
ADR=docs/v3/ARCHITECTURE.md
SD=docs/v3/SAVANT-DATA.md
ADAPTER_DIR=functions/src/adapters/savant
STUB_DIR=$ADAPTER_DIR/stub
MOVED_FILES=(
	packages/mlb-api/src/savant.ts
	functions/src/mappers/savant.ts
	functions/src/mappers/savant.test.ts
	fixtures/raw/savant-gf-823823.json
	fixtures/raw/savant-field-3313.svg
	fixtures/raw/savant-field-4169.svg
	fixtures/savant-fields.json
)
FORBIDDEN=('baseballsavant.mlb.com/gf' '/gf?game_pk' 'site-core/images/fields' 'parseSavantGameFeedResponse' 'mapSavantGameFeed' 'SavantGameFeedResponse' 'savantGameFeedUrl')

has_pkg=""
[ -f "$PKG/package.json" ] && grep -qF "\"name\": \"$PKG_NAME\"" "$PKG/package.json" && has_pkg=1

node scripts/backlog-vault/text-records.ts newest S296 >"$TMP/story.md" 2>/dev/null || bad 1 "no text record for S296"
story_own_changed_files S296 "$BASE" . >"$TMP/changed"

# functions' S296 tests run once (every test file under functions/src naming "S296 AC", no workerd files, plus the named
# ones); run_tagged then reads that run's results.
run_functions()
{
	local files
	files="$(cd functions && { grep -rlF --include='*.test.ts' -- "S296 AC" src 2>/dev/null | grep -v '\.workerd\.test\.ts$'; printf '%s\n' "$@"; } | sort -u | grep -v '^$')"
	[ -z "$files" ] && return
	# shellcheck disable=SC2086
	(cd functions && pnpm exec vitest run $files --coverage.enabled=false --reporter=json --outputFile="$TMP/functions.json" >"$TMP/functions.log" 2>&1) || true
}

# run_tagged <check> <tag> — fails unless functions' run holds a test named <tag> and every such test passed.
run_tagged()
{
	local id="$1" tag="$2"
	if [ ! -f "$TMP/functions.json" ]; then
		bad "$id" "functions ran no S296 test"
		return
	fi
	node -e '
		const r = require(process.argv[1]);
		const tag = process.argv[2];
		const tests = r.testResults.flatMap((f) => f.assertionResults).filter((t) => (t.ancestorTitles.join(" ") + " " + t.title).includes(tag));
		const failed = tests.filter((t) => t.status !== "passed");
		if (tests.length === 0) { console.log("no test names \"" + tag + "\""); process.exit(1); }
		if (failed.length) { console.log(failed.map((t) => t.title + ": " + t.status).join("; ")); process.exit(1); }
	' "$TMP/functions.json" "$tag" >"$TMP/tag.log" 2>&1 || bad "$id" "'$tag': $(cat "$TMP/tag.log")"
}

# file_passed <check> <file under functions/> — fails unless that file ran in functions' run and none of its tests failed.
file_passed()
{
	local id="$1" file="$2"
	[ -f "$TMP/functions.json" ] || {
		bad "$id" "functions ran no tests"
		return
	}
	node -e '
		const r = require(process.argv[1]);
		const f = r.testResults.find((t) => t.name.endsWith("/" + process.argv[2]));
		if (!f) { console.log("did not run"); process.exit(1); }
		const failed = f.assertionResults.filter((t) => t.status !== "passed");
		if (f.status !== "passed" || failed.length) { console.log(failed.map((t) => t.title).join("; ") || f.message); process.exit(1); }
	' "$TMP/functions.json" "$file" >"$TMP/file.log" 2>&1 || bad "$id" "$file: $(head -c 400 "$TMP/file.log")"
}

run_functions src/services/fixture-823823.test.ts src/adapters/http/user-agent-law.test.ts

# non_test_hits <fixed string> — non-test files under the AC 4 folders naming it (graders scripts/verify-*.sh aside).
non_test_hits()
{
	grep -rlF -- "$1" functions/src packages web/src tools e2e scripts 2>/dev/null \
		| grep -vE '(\.test\.tsx?|\.workerd\.test\.ts)$|/node_modules/|/dist/|/coverage/|^scripts/verify-[^/]+\.sh$'
}

# --- Check 1: AC 1: the owner's answers ---
grep -E '^\*\*Owner answer:\*\*' "$TMP/story.md" >"$TMP/answers.txt"
for p in a b c d e; do
	lines=$(grep -E "^\*\*Owner answer:\*\* \($p\) " "$TMP/answers.txt")
	if [ -z "$lines" ]; then
		bad 1 "no '**Owner answer:** ($p) …' line"
		continue
	fi
	grep -qiF 'asked' <<<"$lines" || bad 1 "the ($p) answer does not name the question it answers"
	grep -qE '\*"[^"]+"\*' <<<"$lines" || bad 1 "the ($p) answer quotes no owner words (*\"…\"*)"
done
pin_answer()
{
	grep -qF "*\"$2\"*" <<<"$(grep -E "^\*\*Owner answer:\*\* \($1\) " "$TMP/answers.txt")" || bad 1 "the ($1) answer does not quote the owner's *\"$2\"*"
}
pin_answer a "Fetching and reading move (Recommended)"
pin_answer c "Yes, go ahead (Recommended)"
pin_answer d "Fail the deploy (Recommended)"
pin_answer e "Raw moves, figures stay (Recommended)"

# --- Check 2: AC 2: ADR-031 ---
adr="$(awk '/^### ADR-031 /{f=1; print; next} f && /^### ADR-|^## /{exit} f' "$ADR" 2>/dev/null)"
if [ -z "$adr" ]; then
	bad 2 "$ADR has no '### ADR-031 …' section"
else
	status="$(grep -m1 -E '^\*\*Status:' <<<"$adr")"
	grep -qiE '^\*\*Status: accepted' <<<"$status" || bad 2 "ADR-031's Status line is not accepted: ${status:-none}"
	b_quote="$(grep -E '^\*\*Owner answer:\*\* \(b\) ' "$TMP/answers.txt" | grep -oE '\*"[^"]+"\*' | head -1)"
	if [ -z "$b_quote" ]; then
		bad 2 "AC 1(b) has no quoted answer for ADR-031's Status line to carry"
	else
		grep -qF -- "$b_quote" <<<"$status" || bad 2 "ADR-031's Status line does not quote AC 1(b)'s answer $b_quote"
	fi
	for w in baseball-theater-savant --frozen-lockfile ci.yml deploy.yml design-capture.yml copy-baseball-data.yml preview-cleanup.yml turbo.json build-inputs.ts wrangler.jsonc stub; do
		grep -qF -- "$w" <<<"$adr" || bad 2 "ADR-031 does not name $w"
	done
fi

# --- Check 3: AC 3: the package's tests ---
if [ -n "$has_pkg" ]; then
	# The package's tests read BT's code and files (its projection test, PERCENTILE_METRICS, the tolerance, the
	# migrations) from the tree under test, this one, never the main checkout (ADR-031 rule 10). Read before the cd.
	pub="$PWD"
	(cd "$PKG" && BT_PUBLIC_DIR="$pub" pnpm test >"$TMP/pkg-test.log" 2>&1) || bad 3 "the package's test command failed in $PKG: $(tail -5 "$TMP/pkg-test.log" | tr '\n' ' ')"
	g="$(grep -rnE '(^|[^.A-Za-z0-9_$])fetch\(' "$PKG/src" --include='*.ts' 2>/dev/null | grep -vE '\.test\.ts:')"
	[ -z "$g" ] || bad 3 "the package's source calls a global fetch(: $(head -3 <<<"$g" | tr '\n' ' ')"
	if [ -f "$PKG/README.md" ]; then
		grep -qF 'pnpm test' "$PKG/README.md" || bad 3 "the package's README does not say how to run its tests (pnpm test)"
		grep -qiE 'drift' "$PKG/README.md" || bad 3 "the package's README does not say how to run its drift scan"
	else
		bad 3 "the package has no README.md"
	fi
else
	echo "SKIPPED: private package tests (no package)"
	[ "${BT_SAVANT_REQUIRE_PACKAGE:-}" = "1" ] && bad 3 "BT_SAVANT_REQUIRE_PACKAGE=1 and no package at $PKG"
fi

# --- Check 4: AC 4: gone from this repository ---
for s in "${FORBIDDEN[@]}"; do
	h="$(non_test_hits "$s")"
	[ -z "$h" ] || bad 4 "non-test files still name '$s': $(tr '\n' ' ' <<<"$h")"
done
story_own_diff S296 "$BASE" --name-only --diff-filter=D >"$TMP/deleted" 2>/dev/null
for f in "${MOVED_FILES[@]}"; do
	[ -e "$f" ] && bad 4 "$f is still here"
	grep -qxF -- "$f" "$TMP/deleted" || bad 4 "the story's own diff does not delete $f"
done
for f in $(git ls-files fixtures/raw | grep -E '^fixtures/raw/savant-(gf|field)-'); do
	bad 4 "$f is a Savant recording AC 1(e) moves"
done
[ -f fixtures/game-823823.json ] && grep -qF '"savant"' fixtures/game-823823.json || bad 4 "fixtures/game-823823.json lost its savant projection (AC 1(e): the figures stay)"

# --- Check 5: AC 5: one adapter, a stub, the public path ---
importers="$(grep -rlE "from \"$PKG_NAME\"|import\(\"$PKG_NAME\"\)" functions/src --include='*.ts' 2>/dev/null | grep -vE '\.test\.ts$')"
[ "$(grep -c . <<<"$importers")" = "1" ] || bad 5 "want exactly one non-test file under functions/src importing $PKG_NAME, found: $(tr '\n' ' ' <<<"$importers")"
grep -qE "^$ADAPTER_DIR/" <<<"$importers" || bad 5 "the file importing $PKG_NAME is not under $ADAPTER_DIR/"
if [ -f "$STUB_DIR/package.json" ] && grep -qF "\"name\": \"$PKG_NAME\"" "$STUB_DIR/package.json"; then
	stub_src="$(cat "$STUB_DIR"/*.ts 2>/dev/null)"
	grep -qE 'null' <<<"$stub_src" || bad 5 "the stub's source answers no null"
	grep -qiE 'stub|public checkout|without the (private )?package' <<<"$stub_src" || bad 5 "the stub's comment does not say why it answers nothing"
else
	bad 5 "$STUB_DIR/package.json is not a package named $PKG_NAME"
fi
adapter_src="$(cat $(grep -E "^$ADAPTER_DIR/" <<<"$importers") 2>/dev/null)"
grep -qE 'console\.(info|log|warn)' <<<"$adapter_src" || bad 5 "the adapter does not log which it composed"
file_passed 5 src/services/fixture-823823.test.ts
# S2's regeneration proof keeps its meaning (AC 5): the test still byte-compares both regenerated files with the committed
# ones, every field included, and the committed game file still holds the savant projection (check 4), so the regeneration
# must write it. The compare is pinned as S2 wrote it; file_passed above fails a skipped or failing test.
REGEN=functions/src/services/fixture-823823.test.ts
grep -qF 'for (const file of ["game-823823.json", "plays-823823.json"])' "$REGEN" 2>/dev/null || bad 5 "$REGEN no longer loops over game-823823.json and plays-823823.json"
grep -qF 'expect(readFileSync(path.join(out, file), "utf8"), file).toBe(readFileSync(path.join(FIXTURES, file), "utf8"));' "$REGEN" 2>/dev/null || bad 5 "$REGEN no longer byte-compares each regenerated file with the committed one"
grep -qF 'await recordNormalized(' "$REGEN" 2>/dev/null || bad 5 "$REGEN no longer regenerates through recordNormalized"
run_tagged 5 "S296 AC 5"
# The public path: a temporary worktree of this tree (HEAD plus uncommitted and untracked changes) with the package
# made unavailable (BT_SAVANT_DIR naming an empty directory), installed offline from the store.
if git worktree add --detach "$WT" HEAD >/dev/null 2>&1; then
	git diff HEAD --binary >"$TMP/wip.patch"
	[ -s "$TMP/wip.patch" ] && (cd "$WT" && git apply --whitespace=nowarn "$TMP/wip.patch") >/dev/null 2>&1
	git ls-files --others --exclude-standard -z | while IFS= read -r -d '' u; do
		mkdir -p "$WT/$(dirname "$u")" && cp -p "$u" "$WT/$u"
	done
	mkdir -p "$TMP/no-savant"
	if (cd "$WT" && BT_SAVANT_DIR="$TMP/no-savant" pnpm install --frozen-lockfile --offline >"$TMP/wt-install.log" 2>&1); then
		ref="$(cat "$WT/functions/.savant-ref" 2>/dev/null)"
		[ "$ref" = "stub" ] || bad 5 "without the package the install linked '${ref:-nothing}', not the stub"
		(cd "$WT" && BT_SAVANT_DIR="$TMP/no-savant" pnpm --filter @bt/functions typecheck >"$TMP/wt-tc.log" 2>&1) || bad 5 "@bt/functions typecheck fails without the package: $(tail -5 "$TMP/wt-tc.log" | tr '\n' ' ')"
		wt_files="$(cd "$WT/functions" && { grep -rlF --include='*.test.ts' -- "S296 AC" src 2>/dev/null | grep -v '\.workerd\.test\.ts$'; echo src/services/fixture-823823.test.ts; } | sort -u)"
		# shellcheck disable=SC2086
		(cd "$WT/functions" && BT_SAVANT_DIR="$TMP/no-savant" pnpm exec vitest run $wt_files --coverage.enabled=false >"$TMP/wt-test.log" 2>&1) || bad 5 "the S296 tests fail without the package: $(tail -5 "$TMP/wt-test.log" | tr '\n' ' ')"
	else
		bad 5 "pnpm install --frozen-lockfile fails without the package: $(tail -5 "$TMP/wt-install.log" | tr '\n' ' ')"
	fi
else
	bad 5 "could not make a temporary worktree"
fi

# --- Check 6: AC 6: law L19 ---
run_tagged 6 "S296 AC 6"
for m in fetchSavantGameFeed fetchVenueField; do
	grep -qE "^\s*$m: " functions/src/test/mlb-request-table.ts 2>/dev/null || bad 6 "mlb-request-table.ts has no $m row"
done
file_passed 6 src/adapters/http/user-agent-law.test.ts

# --- Check 7: AC 7: only functions imports it ---
# AC 7 bars importing it or naming it as a dependency, not mentioning it (a port's comment in packages/ports may name it).
h="$(grep -rlE "(from|import|require\()[[:space:]]*\(?[[:space:]]*[\"']$PKG_NAME(/[^\"']*)?[\"']" web packages e2e tools \
	--include='*.ts' --include='*.tsx' --include='*.js' --include='*.jsx' --include='*.mjs' --include='*.cjs' \
	--exclude-dir=node_modules --exclude-dir=dist --exclude-dir=coverage 2>/dev/null)"
[ -z "$h" ] || bad 7 "files outside functions import $PKG_NAME: $(tr '\n' ' ' <<<"$h")"
while IFS= read -r pj; do
	case "$pj" in package.json | functions/package.json | "$STUB_DIR/package.json") continue ;; esac
	node -e '
		const p = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"));
		const fields = ["dependencies", "devDependencies", "peerDependencies", "optionalDependencies", "bundleDependencies", "bundledDependencies"];
		process.exit(fields.some((f) => Array.isArray(p[f]) ? p[f].includes(process.argv[2]) : p[f] && Object.prototype.hasOwnProperty.call(p[f], process.argv[2])) ? 1 : 0);
	' "$pj" "$PKG_NAME" 2>/dev/null || bad 7 "$pj names $PKG_NAME as a dependency"
done < <(git ls-files '*package.json'; git ls-files --others --exclude-standard '*package.json')
grep -qF 'adapters/savant/' functions/src/services/data-classification.ts 2>/dev/null || bad 7 "the data-classification manifest does not label $ADAPTER_DIR/"
if [ -n "$has_pkg" ]; then
	(cd web && pnpm exec vite build --outDir "$TMP/web-dist" --emptyOutDir >"$TMP/web-build.log" 2>&1) || bad 7 "the web build failed: $(tail -3 "$TMP/web-build.log" | tr '\n' ' ')"
	wh="$(grep -rlF -- "$PKG_NAME" "$TMP/web-dist" 2>/dev/null)"
	[ -z "$wh" ] || bad 7 "the web build names $PKG_NAME: $wh"
fi

# --- Check 8: AC 8: docs and comments ---
grep -qF 'baseball-theater-savant' "$SD" || bad 8 "$SD does not name baseball-theater-savant"
grep -qF 'ADR-031' "$SD" || bad 8 "$SD does not name ADR-031"
node tools/comments-stale/comments-stale.js --base "$BASE" >"$TMP/stale.log" 2>&1 || bad 8 "pnpm comments:stale exited nonzero: $(tail -3 "$TMP/stale.log" | tr '\n' ' ')"
while IFS= read -r line; do
	f="${line%%: *}"
	rest="${line#*: }"
	sym="${rest%% —*}"
	grep -xF -- "$f" "$TMP/changed" >/dev/null || continue
	ok=""
	for k in ${COMMENTS_STILL_TRUE[@]+"${COMMENTS_STILL_TRUE[@]}"}; do [ "${k%% *}" = "$f:$sym" ] && ok=1; done
	[ -n "$ok" ] || bad 8 "comments:stale flags $f: $sym (code changed, comment did not) and COMMENTS_STILL_TRUE does not name it"
done < <(grep -E ' — code changed, comment did not' "$TMP/stale.log")

# --- Check 9: AC 9: coverage floors never lowered ---
for cfg in functions/vitest.config.ts packages/mlb-api/vitest.config.ts; do
	git show "$BASE:$cfg" >"$TMP/cfg.base" 2>/dev/null || continue
	for k in lines functions branches statements; do
		was="$(grep -E "^\s*$k: [0-9.]+," "$TMP/cfg.base" | head -1 | grep -oE '[0-9.]+')"
		now="$(grep -E "^\s*$k: [0-9.]+," "$cfg" 2>/dev/null | head -1 | grep -oE '[0-9.]+')"
		[ -z "$was" ] && continue
		node -e 'process.exit(Number(process.argv[2]) >= Number(process.argv[1]) ? 0 : 1)' "$was" "${now:-0}" || bad 9 "$cfg's $k floor fell from $was to ${now:-nothing}"
	done
done

# --- Check 11: AC 11: S237's cross-check lives in the private repository ---
h="$(git ls-files fixtures functions/src/test | grep -iE 'percentile-rankings|bat-tracking|exit[-_]velocity|statcast_leaderboard')"
[ -z "$h" ] || bad 11 "Savant cross-check files in this repository: $(tr '\n' ' ' <<<"$h")"
# Parsing is code or a data table, never a recorded MLB document (game 823823's content names a "bat-tracking" article).
h="$(grep -rliE 'percentile-rankings|bat-tracking|leaderboard/statcast' fixtures functions/src/test --include='*.ts' --include='*.js' --include='*.mjs' --include='*.csv' 2>/dev/null)"
[ -z "$h" ] || bad 11 "code or tables under fixtures/ or functions/src/test/ name Savant's leaderboards: $(tr '\n' ' ' <<<"$h")"
grep -qE 'cross-check.*(private Savant repository|baseball-theater-savant)' "$SD" || bad 11 "$SD does not say the cross-check lives in the private repository"
if [ -n "$has_pkg" ]; then
	grep -rqF -- "S296 AC 11" "$PKG/src" "$PKG/test" 2>/dev/null || bad 11 "the package holds no test named 'S296 AC 11'"
	d="$(grep -rnE 'PERCENTILE_CLOSENESS_TOLERANCE\s*=' "$PKG" --include='*.ts' --exclude-dir=node_modules 2>/dev/null)"
	[ -z "$d" ] || bad 11 "the package defines its own PERCENTILE_CLOSENESS_TOLERANCE: $d"
	for w in percentile-rankings 'type=batter' 'type=pitcher' bat-tracking 'stats=season' 'min='; do
		grep -qF -- "$w" "$PKG/README.md" 2>/dev/null || bad 11 "the package's README does not record '$w'"
	done
fi

# --- Check 12: Status done ---
[ "$(story_snapshot_status S296)" = "done" ] || bad 12 "S296's snapshot does not record Status done"

# --- Check 13: fence ---
fence='^(packages/mlb-api/|packages/ports/|functions/src/|functions/package\.json$|functions/tsconfig\.json$|functions/vitest\.config\.ts$|functions/vitest\.workers\.config\.ts$|package\.json$|pnpm-lock\.yaml$|\.npmrc$|\.gitignore$|fixtures/|docs/v3/ARCHITECTURE\.md$|docs/v3/SAVANT-DATA\.md$|changelog\.d/S296\.md$|turbo\.json$|pnpm-workspace\.yaml$|wrangler\.jsonc$|\.github/workflows/(ci|deploy|design-capture|copy-baseball-data|preview-cleanup)\.yml$|scripts/verify-S296\.sh$)'
{
	cat "$TMP/changed"
	cat "$TMP/deleted"
} | sort -u | while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -qE "$fence" <<<"$f" || echo "$f"
done >"$TMP/outside"
# The one line outside the /goal path list the owner allowed (2026-12-04, asked whether S296 may change it: chose
# *"Allow the one line (Recommended)"*): e2e/select-specs.test.ts's expected list of functions' @bt dependencies gains
# "@bt/savant" (ADR-031 rule 3), and nothing else in that file changes. So the file leaves the outside list only when the
# story's own diff of it is one line out and one line in, the new line being the old one with `, "@bt/savant"` added.
E2E_LINE=e2e/select-specs.test.ts
if grep -qxF -- "$E2E_LINE" "$TMP/outside"; then
	ns="$(story_own_diff S296 "$BASE" --numstat -- "$E2E_LINE" | awk '{ a += $1; d += $2 } END { print a + 0, d + 0 }')"
	story_own_diff S296 "$BASE" -U0 -- "$E2E_LINE" >"$TMP/e2e.diff"
	old="$(grep -E '^-[^-]' "$TMP/e2e.diff" | cut -c2-)"
	new="$(grep -E '^\+[^+]' "$TMP/e2e.diff" | cut -c2-)"
	if [ "$ns" = "1 1" ] && [ "$new" = "${old/\"@bt\/ports\"]/\"@bt/ports\", \"@bt/savant\"]}" ] && [ "$new" != "$old" ]; then
		grep -vxF -- "$E2E_LINE" "$TMP/outside" >"$TMP/outside.kept"
		mv "$TMP/outside.kept" "$TMP/outside"
	else
		bad 13 "$E2E_LINE changes more than its one allowed line (added/deleted: $ns), or that line does not just add \"@bt/savant\" after \"@bt/ports\""
	fi
fi
while IFS= read -r f; do bad 13 "outside the fence: $f"; done <"$TMP/outside"
git cat-file -e "$BASE:scripts/verify-S296.sh" 2>/dev/null && bad 13 "scripts/verify-S296.sh existed before S296 (it may only be created)"

report "verify-S296"
exit $?
