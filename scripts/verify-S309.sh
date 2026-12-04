#!/usr/bin/env bash
# Grader for story S309 — `pnpm design:capture <ID>` runs exactly e2e/design/<ID>.spec.ts, wherever the checkout is,
# refuses what can't be one spec, and its captures write only that story's folder. A commit-time proof of this story
# (S84). Contract: frame note 00, "Verify-script contract" (docs/v3/backlog/frame/).
#
# No network, no browser, no server: every capture command here is given `--list` (Playwright's own listing, which
# collects the tests and runs none), so even the red run on the old command, which matched every spec in a folder
# whose path held the ID, writes nothing. Its only writes are under /tmp (a copy of the checkout at a path holding
# S10, Playwright's output folder, the coverage report). Does its own checking (never `pnpm verify`, which
# `scripts/audit.sh story` runs and records for AC 5); runs only the story's own Vitest file, by path.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: pnpm design:capture S10 --list lists tests from e2e/design/S10.spec.ts only, from this checkout and from a copy at a path holding S10, and the spec's path lists the same; the resolver is exported from e2e/select-specs.ts and its 'S309 AC 1' tests in e2e/select-specs.test.ts are present and pass"
check 2 "AC 2: pnpm design:capture with no ID, with two IDs, with an ID and another spec, and with an ID whose spec doesn't exist each exits nonzero, lists no test, says which, and leaves docs/v3/design-checks/ unchanged; its 'S309 AC 2' tests are present and pass"
check 3 "AC 3: capture in e2e/design/helpers.ts calls the write rule exported from e2e/select-specs.ts before it makes a folder or writes; importing select-specs.ts runs nothing; its 'S309 AC 3' tests (only the run's story's folder; any other story, a non-story spec or a run with no story throws) are present and pass"
check 4 "AC 4: e2e's test.include holds select-specs.test.ts and its coverage counts select-specs.ts (coverage.include, when set, names it); no floor is lower than at the base; the unit's tests pass with their coverage floors"
check 5 "AC 6 and the fence: no file outside package.json, e2e/select-specs.ts, e2e/select-specs.test.ts, e2e/design/helpers.ts, e2e/design-capture.ts, e2e/vitest.config.ts, changelog.d/ and the new scripts/verify-S309.sh; package.json changes only its design:capture script; S309's snapshot records done"

# The stage commit S309 is cut from.
BASE=61d7733c96aeb95462f303084e2cb52b24d75c71

TMP="$(mktemp -d /tmp/verify-S309.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
# Playwright's own output (traces, the last-run file) goes under /tmp, never the tree (playwright.config.ts).
export BT_E2E_OUTPUT="$TMP/pw-out"

story_own_changed_files S309 "$BASE" . >"$TMP/changed"

# --- The story's own unit tests, run once with e2e's coverage floors (the 60-second budget) ---
(cd e2e && pnpm exec vitest run select-specs.test.ts --coverage --coverage.reporter=json-summary \
	--coverage.reportsDirectory="$TMP/cov" --reporter=json --outputFile="$TMP/e2e.json" >"$TMP/e2e.log" 2>&1)
e2e_status=$?
[ -f "$TMP/e2e.json" ] && node -e '
	const r = require(process.argv[1]);
	for (const a of r.testResults.flatMap((t) => t.assertionResults)) console.log(`${a.status}\t${a.fullName.replace(/\n/g, " ")}`);
' "$TMP/e2e.json" >"$TMP/results.tsv"

# want_tests <check> <prefix> — at least one test whose title starts "<prefix>" is written in the test file, every
# such test ran, and each passed.
want_tests() {
	local id="$1" prefix="$2" n
	if ! has_match -F -- "$prefix" <e2e/select-specs.test.ts 2>/dev/null; then
		bad "$id" "e2e/select-specs.test.ts has no test named '${prefix}…'"
		return
	fi
	[ -f "$TMP/results.tsv" ] || { bad "$id" "e2e's tests did not run; '${prefix}…' not proven"; return; }
	n="$(awk -F'\t' -v t="$prefix" 'index($2, t)' "$TMP/results.tsv" | wc -l | tr -d ' ')"
	[ "$n" -gt 0 ] || bad "$id" "no '${prefix}…' test ran"
	awk -F'\t' -v t="$prefix" 'index($2, t) && $1 != "passed" { print $1 ": " $2 }' "$TMP/results.tsv" >"$TMP/notpassed"
	[ -s "$TMP/notpassed" ] && bad "$id" "not passed: $(tr '\n' ' ' <"$TMP/notpassed")"
}

# code_lines <file> — the file's lines with whole-line comments dropped (//, /** … */ bodies, #).
code_lines() { grep -vE '^[[:space:]]*(#|//|\*|/\*\*)' "$1" 2>/dev/null; }

# listed_files <log> — the spec files a `--list` run names, one per line, sorted and unique.
listed_files() { grep -oE '› [^ ]+\.spec\.ts:[0-9]+' "$1" | sed -E 's/^› //; s/:[0-9]+$//' | sort -u; }

# capture_in <dir> <log> <args>… — `pnpm design:capture <args>…` run in <dir>; its output to <log>, its exit code out.
capture_in() {
	local dir="$1" log="$2"
	shift 2
	(cd "$dir" && pnpm --silent design:capture "$@" >"$log" 2>&1)
	echo $?
}

# want_only_s10 <where> <log> <status> — a listing that exits 0 and names e2e/design/S10.spec.ts and no other spec.
want_only_s10() {
	local where="$1" log="$2" status="$3" files
	files="$(listed_files "$log")"
	[ "$status" -eq 0 ] || bad 1 "$where: exit $status: $(tail -3 "$log" | tr '\n' ' ')"
	[ "$files" = "design/S10.spec.ts" ] || bad 1 "$where: listed $(echo "${files:-no spec}" | tr '\n' ' ')(want design/S10.spec.ts only)"
}

# --- Check 1: AC 1: one ID, one spec ---
code_lines e2e/select-specs.ts | has_match -E '^export function resolveDesignCapture\(' ||
	bad 1 "e2e/select-specs.ts exports no resolveDesignCapture"
want_tests 1 "S309 AC 1:"
want_only_s10 "pnpm design:capture S10 --list (this checkout)" "$TMP/here.log" "$(capture_in . "$TMP/here.log" S10 --list)"
want_only_s10 "pnpm design:capture e2e/design/S10.spec.ts --list" "$TMP/path.log" "$(capture_in . "$TMP/path.log" e2e/design/S10.spec.ts --list)"
# A copy of the checkout's e2e unit at a path holding the ID (a worktree's `.claude/worktrees/S10/`): the files as they
# stand (tracked and new, never ignored ones), with the checkout's installed packages, and the fixtures and web
# sources the specs read as they load, linked in (only the spec files' own paths decide what Playwright selects).
COPY="$TMP/worktrees/S10"
mkdir -p "$COPY"
git ls-files -z -co --exclude-standard -- e2e package.json tsconfig.base.json | tar --null -T - -cf - 2>/dev/null | tar -xf - -C "$COPY"
for d in node_modules fixtures web; do ln -s "$PWD/$d" "$COPY/$d"; done
want_only_s10 "pnpm design:capture S10 --list (from $COPY)" "$TMP/copy.log" "$(capture_in "$COPY" "$TMP/copy.log" S10 --list)"

# --- Check 2: AC 2: refused when it can't be one spec ---
want_tests 2 "S309 AC 2:"
before="$(git status --porcelain -- docs/v3/design-checks)"
# refused <case> <words> <args>… — the command exits nonzero, lists no test and says <words> (an ERE).
refused() {
	local name="$1" words="$2" status log="$TMP/refused-$RANDOM.log"
	shift 2
	status="$(capture_in . "$log" "$@")"
	[ "$status" -ne 0 ] || bad 2 "$name: exit 0"
	has_match -E '^Total: [0-9]+ test|Listing tests' <"$log" && bad 2 "$name: Playwright listed tests: $(grep -m1 '^Total:' "$log")"
	has_match -iE "$words" <"$log" || bad 2 "$name: does not say '$words': $(head -3 "$log" | tr '\n' ' ')"
}
refused "no ID" "no story ID" --list
refused "two IDs" "more than one" S10 S11 --list
refused "an ID and another spec" "more than one" S10 e2e/design/S106.spec.ts --list
refused "an ID with no spec" "e2e/design/S9999\.spec\.ts does not exist" S9999 --list
[ "$(git status --porcelain -- docs/v3/design-checks)" = "$before" ] || bad 2 "docs/v3/design-checks/ changed: $(git status --porcelain -- docs/v3/design-checks | head -3 | tr '\n' ' ')"

# --- Check 3: AC 3: only that story's folder is written ---
want_tests 3 "S309 AC 3:"
code_lines e2e/select-specs.ts | has_match -E '^export function captureStory\(' || bad 3 "e2e/select-specs.ts exports no captureStory"
code_lines e2e/design/helpers.ts | has_match -E '^import \{[^}]*\bcaptureStory\b[^}]*\} from "\.\./select-specs\.(js|ts)";' ||
	bad 3 "e2e/design/helpers.ts does not import captureStory from ../select-specs"
# Inside capture: the rule is asked before any folder is made or file written there.
body="$(awk '/^export async function capture\(/,/^}/' e2e/design/helpers.ts | grep -vE '^[[:space:]]*(//|\*|/\*\*)')"
rule_at="$(grep -n 'captureStory(' <<<"$body" | head -1 | cut -d: -f1)"
mkdir_at="$(grep -n 'mkdirSync(' <<<"$body" | head -1 | cut -d: -f1)"
shot_at="$(grep -n 'screenshot(' <<<"$body" | head -1 | cut -d: -f1)"
[ -n "$rule_at" ] || bad 3 "capture in e2e/design/helpers.ts does not call captureStory"
[ -n "$rule_at" ] && [ -n "$mkdir_at" ] && [ "$rule_at" -gt "$mkdir_at" ] && bad 3 "capture makes its folder (line $mkdir_at of it) before it asks captureStory (line $rule_at)"
[ -n "$rule_at" ] && [ -n "$shot_at" ] && [ "$rule_at" -gt "$shot_at" ] && bad 3 "capture writes (line $shot_at of it) before it asks captureStory (line $rule_at)"
code_lines e2e/select-specs.ts | has_match -E '^if \(import\.meta\.main\) main\(' || bad 3 "e2e/select-specs.ts no longer runs main only under import.meta.main"
imported="$(node --input-type=module -e 'await import(process.argv[1]);' "$PWD/e2e/select-specs.ts" 2>&1)"
[ $? -eq 0 ] && [ -z "$imported" ] || bad 3 "importing e2e/select-specs.ts printed or failed: $imported"

# --- Check 4: AC 4: its unit test runs and is counted ---
node --input-type=module -e '
	const { pathToFileURL } = await import("node:url");
	const c = (await import(pathToFileURL(process.argv[1]).href)).default;
	const inc = c.test?.include ?? [];
	const cov = c.test?.coverage?.include;
	if (!inc.includes("select-specs.test.ts")) { console.log(`test.include is ${JSON.stringify(inc)}`); process.exit(1); }
	if (cov && !cov.some((p) => p === "select-specs.ts" || p.endsWith("/select-specs.ts"))) { console.log(`coverage.include is ${JSON.stringify(cov)}`); process.exit(1); }
' "$PWD/e2e/vitest.config.ts" >"$TMP/cfg.log" 2>&1 || bad 4 "e2e/vitest.config.ts: $(tail -2 "$TMP/cfg.log" | tr '\n' ' ')"
# floors <file> — "lines branches functions statements" from a vitest.config's thresholds block.
floors() { awk '/thresholds:/,/}/' "$1" | grep -oE '(lines|branches|functions|statements): [0-9.]+' | sort | awk '{ printf "%s%s", sep, $0; sep = ", " }'; }
git show "$BASE:e2e/vitest.config.ts" >"$TMP/base-config.ts"
for k in lines branches functions statements; do
	was="$(floors "$TMP/base-config.ts" | grep -oE "$k: [0-9.]+" | cut -d' ' -f2)"
	now="$(floors e2e/vitest.config.ts | grep -oE "$k: [0-9.]+" | cut -d' ' -f2)"
	[ -n "$now" ] || { bad 4 "e2e/vitest.config.ts has no $k floor"; continue; }
	awk -v a="$now" -v b="$was" 'BEGIN { exit !(a + 0 < b + 0) }' && bad 4 "the $k floor fell from $was to $now"
done
[ "$e2e_status" -eq 0 ] || bad 4 "e2e's tests with coverage exited $e2e_status: $(grep -m3 -E 'does not meet|FAIL|Error' "$TMP/e2e.log" | tr '\n' ' ')"
[ -f "$TMP/cov/coverage-summary.json" ] && has_match -F '/e2e/select-specs.ts"' <"$TMP/cov/coverage-summary.json" ||
	bad 4 "e2e's coverage report does not count e2e/select-specs.ts"

# --- Check 5: AC 6 and the fence ---
outside="$(grep -vE '^(package\.json|e2e/select-specs\.ts|e2e/select-specs\.test\.ts|e2e/design/helpers\.ts|e2e/design-capture\.ts|e2e/vitest\.config\.ts|changelog\.d/.+|scripts/verify-S309\.sh)$' "$TMP/changed")"
[ -z "$outside" ] || bad 5 "files outside the fence: $(echo "$outside" | tr '\n' ' ')"
git cat-file -e "$BASE:scripts/verify-S309.sh" 2>/dev/null && bad 5 "scripts/verify-S309.sh existed at the base; the story may only create it"
git show "$BASE:package.json" >"$TMP/base-package.json"
node -e '
	const [was, now] = process.argv.slice(1).map((f) => JSON.parse(require("node:fs").readFileSync(f, "utf8")));
	const strip = (p) => ({ ...p, scripts: { ...p.scripts, "design:capture": null } });
	const a = JSON.stringify(strip(was)), b = JSON.stringify(strip(now));
	if (a !== b) { console.log("package.json changes more than its design:capture script"); process.exit(1); }
	if (!now.scripts?.["design:capture"]) { console.log("package.json has no design:capture script"); process.exit(1); }
' "$TMP/base-package.json" package.json >"$TMP/pkg.log" 2>&1 || bad 5 "$(cat "$TMP/pkg.log")"
[ "$(story_snapshot_status S309)" = "done" ] || bad 5 "S309's snapshot does not record done (scripts/audit.sh story S309 writes it)"

report "verify-S309"
exit $?
