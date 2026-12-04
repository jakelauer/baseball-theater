#!/usr/bin/env bash
# Grader for story S307 — e2e's coverage counts only the spec selector (`select-specs.ts`, the one file its unit test
# targets), so a new browser-check helper no longer fails `pnpm verify` (owner, 2026-12-02: *"Measure select-specs.ts
# only (Recommended)"*). A commit-time proof of this story (S84). Contract: frame note 00, "Verify-script contract".
# No network. No writes outside /tmp: the e2e unit's coverage report goes to a temporary folder, and AC 3's plant lives
# only in a temporary copy of the unit (a throwaway git checkout, since the selector's CLI tests diff HEAD) that the
# trap removes on any exit. Does its own checking (never `pnpm verify`: AC 4 is proven by `scripts/audit.sh story`'s
# own `pnpm verify` run, which the ledger records); runs only the e2e unit's one Vitest file.
# Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q`: under pipefail an early-exiting
# grep -q gives the writer SIGPIPE, so a present match could report as missing.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: e2e/vitest.config.ts's test.coverage sets include: [\"select-specs.ts\"], test.include stays [\"select-specs.test.ts\"] and the story changes nothing else in the test selection; pnpm --filter @bt/e2e test's coverage summary names select-specs.ts and no other source file"
check 2 "AC 2: each threshold (lines, branches, functions, statements) is the value measured after AC 1 rounded down, none lower than at 492b2259 (22, 94, 92, 22); the story adds a '// Measured <date>: lines …, branches …, functions …, statements ….' comment giving those measured values"
check 3 "AC 3: with an untested e2e/planted-helper.ts (a few exported functions) planted in a temporary copy of the unit, the unit's coverage run passes its thresholds; the plant is removed and no file is left behind"
check 4 "AC 5: S307's snapshot records Status done (story_snapshot_status)"
check 5 "S307 changed no file outside its fence (e2e/vitest.config.ts, changelog.d/S307.md, plus creating scripts/verify-S307.sh) and nothing else under scripts/ or test/"

# The commit S307's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=5d9e0e9bfc4a511ddc0cea2bcc00077e1ab06cd8
CFG=e2e/vitest.config.ts
ROOT="$(pwd)"
KEYS="lines branches functions statements"

TMP="$(mktemp -d /tmp/verify-S307.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT

# The coverage block: from `coverage: {` to its closing `},` at the same two-tab depth (the file is tab-indented, ESLint).
cov_block="$(awk '/^\t\tcoverage: \{/ {f=1} f {print} f && /^\t\t\},$/ {exit}' "$CFG")"
# The story's own changed lines of the config (no context), captured first, then tested.
cfg_diff="$(story_own_diff S307 "$BASE" -U0 -- "$CFG" 2>/dev/null)"
added_lines="$(grep -E '^\+' <<<"$cfg_diff" | grep -vE '^\+\+\+ ')"
removed_lines="$(grep -E '^-' <<<"$cfg_diff" | grep -vE '^--- ')"
# The same without comment lines, for the test-selection check (a comment naming "include" or "root" selects nothing).
added_code="$(grep -vE '^\+[[:space:]]*//' <<<"$added_lines")"
removed_code="$(grep -vE '^-[[:space:]]*//' <<<"$removed_lines")"

# --- Check 1: AC 1: coverage counts only the selector ---
grep -qE $'^\t\t\tinclude: \\["select-specs\\.ts"\\],$' <<<"$cov_block" || bad 1 "test.coverage does not set include: [\"select-specs.ts\"]"
grep -qE $'^\t\tinclude: \\["select-specs\\.test\\.ts"\\],$' "$CFG" || bad 1 "test.include is no longer [\"select-specs.test.ts\"]"
# The test selection is test.include, test.exclude, test.dir and test.root (and coverage's own include/exclude): the
# story removes none of those lines and adds only the coverage include.
grep -qE '^-.*\b(include|exclude|dir|root)\b' <<<"$removed_code" && bad 1 "the story removes a test-selection line: $(grep -E '\b(include|exclude|dir|root)\b' <<<"$removed_code" | head -1)"
sel_added="$(grep -E '\b(include|exclude|dir|root)\b' <<<"$added_code" | grep -vE $'^\\+\t\t\tinclude: \\["select-specs\\.ts"\\],$')"
[ -n "$sel_added" ] && bad 1 "the story adds another test-selection line: $(head -1 <<<"$sel_added")"
COV="$TMP/coverage"
pnpm --filter @bt/e2e run test --coverage.reportsDirectory="$COV" >"$TMP/e2e-test.log" 2>&1
e2e_status=$?
SUMMARY="$COV/coverage-summary.json"
if [ ! -f "$SUMMARY" ]; then
	bad 1 "pnpm --filter @bt/e2e test wrote no coverage summary (exit $e2e_status): $(tail -3 "$TMP/e2e-test.log")"
else
	files="$(node -e 'console.log(Object.keys(require(process.argv[1])).filter((k) => k !== "total").join("\n"))' "$SUMMARY")"
	[ "$files" = "$ROOT/e2e/select-specs.ts" ] || bad 1 "the coverage summary names $(grep -c . <<<"$files") source files, not only e2e/select-specs.ts: $(sed "s#^$ROOT/##" <<<"$files" | tr '\n' ' ')"
fi

# --- Check 2: AC 2: the floors are re-measured and only rise ---
# The floors at 492b2259 (bash 3.2 has no associative arrays, so a variable per key, read through `${!name}`).
old_lines=22 old_branches=94 old_functions=92 old_statements=22
if [ ! -f "$SUMMARY" ]; then
	bad 2 "no coverage summary to measure against (see check 1)"
else
	for k in $KEYS; do
		printf -v "m_$k" '%s' "$(node -e 'console.log(require(process.argv[1]).total[process.argv[2]].pct)' "$SUMMARY" "$k")"
		m="m_$k" o="old_$k"
		floor="$(grep -E $'^\t\t\t\t'"$k:" <<<"$cov_block" | grep -oE '[0-9.]+' | head -1)"
		if [ -z "$floor" ]; then
			bad 2 "the coverage block sets no $k threshold"
			continue
		fi
		awk -v f="$floor" -v m="${!m}" 'BEGIN{exit !(f == int(m))}' || bad 2 "the $k floor is $floor, not the measured ${!m} rounded down ($(awk -v m="${!m}" 'BEGIN{print int(m)}'))"
		awk -v f="$floor" -v o="${!o}" 'BEGIN{exit !(f < o)}' && bad 2 "the $k floor $floor is lower than at 492b2259 (${!o})"
	done
	# The file's form: `// Measured <date>: lines L, branches B, functions F, statements S.`, added by this story.
	measured_line="$(grep -E $'^\\+\t+// .*Measured 20[0-9]{2}-[0-9]{2}-[0-9]{2}[^:]*: lines [0-9.]+, branches [0-9.]+, functions [0-9.]+, statements [0-9.]+' <<<"$added_lines" | tail -1)"
	if [ -z "$measured_line" ]; then
		bad 2 "the story adds no '// Measured <date>: lines …, branches …, functions …, statements ….' comment"
	else
		for k in $KEYS; do
			m="m_$k"
			v="$(grep -oE "$k [0-9.]+" <<<"$measured_line" | head -1 | grep -oE '[0-9.]+$')"
			awk -v v="$v" -v m="${!m}" 'BEGIN{exit !(v + 0 == m + 0)}' || bad 2 "the Measured comment gives $k $v, but the unit measures ${!m}"
		done
	fi
fi

# --- Check 3: AC 3: a new helper no longer moves the floor ---
# A temporary copy of the unit inside a throwaway git checkout: the e2e folder, the workspace package.json files the
# selector's graph reads, the tsconfig.base.json e2e's tsconfig extends, and the checkout's node_modules linked in, so
# Vitest and its coverage provider resolve.
COPY="$TMP/copy"
mkdir -p "$COPY"
cp -R e2e "$COPY/e2e"
rm -rf "$COPY/e2e/coverage" "$COPY/e2e/node_modules" "$COPY/e2e/test-results" "$COPY/e2e/.lighthouseci"
for p in packages/*/package.json functions/package.json web/package.json; do
	mkdir -p "$COPY/$(dirname "$p")"
	cp "$p" "$COPY/$p"
done
cp tsconfig.base.json "$COPY/tsconfig.base.json"
ln -s "$ROOT/node_modules" "$COPY/node_modules"
[ -d e2e/node_modules ] && ln -s "$ROOT/e2e/node_modules" "$COPY/e2e/node_modules"
cat >"$COPY/e2e/planted-helper.ts" <<'TS'
// Planted by scripts/verify-S307.sh (AC 3): an untested helper, as a new browser spec might add.
export function plantedClamp(n: number, lo: number, hi: number): number
{
	if (n < lo)
	{
		return lo;
	}
	if (n > hi)
	{
		return hi;
	}
	return n;
}

export function plantedLabel(name: string, count: number): string
{
	const parts = [name.trim()];
	if (count > 1)
	{
		parts.push(`(${count})`);
	}
	return parts.join(" ");
}

export function plantedFrames(names: string[]): string[]
{
	const out: string[] = [];
	for (const n of names)
	{
		if (n.length > 0 && !out.includes(n))
		{
			out.push(n);
		}
	}
	return out.sort();
}
TS
gitq() { git -C "$COPY" -c user.name=Grader -c user.email=grader@example.com -c core.hooksPath=/dev/null -c commit.gpgsign=false "$@"; }
gitq init -q && gitq add -A . && gitq commit -qm "copy" || bad 3 "could not make the temporary copy's git checkout"
PCOV="$TMP/plant-coverage"
(cd "$COPY/e2e" && node "$ROOT/node_modules/vitest/vitest.mjs" run --coverage --coverage.reporter=text-summary --coverage.reporter=json-summary \
	--coverage.reportsDirectory="$PCOV" --reporter=dot >"$TMP/plant.log" 2>&1)
plant_status=$?
grep -qE 'does not meet .*threshold' "$TMP/plant.log" && bad 3 "with the plant, the thresholds fail: $(grep -E 'does not meet' "$TMP/plant.log" | head -2 | tr '\n' ' ')"
[ "$plant_status" = "0" ] || bad 3 "the copy's coverage run exits $plant_status: $(tail -4 "$TMP/plant.log" | tr '\n' ' ')"
[ -f "$PCOV/coverage-summary.json" ] || bad 3 "the copy's coverage run wrote no summary"
rm -rf "$COPY"
[ -e "$COPY" ] && bad 3 "the temporary copy is still there after removal"
[ -e e2e/planted-helper.ts ] && bad 3 "e2e/planted-helper.ts is left in the working tree"

# --- Check 4: Status done ---
[ "$(story_snapshot_status S307)" = "done" ] || bad 4 "S307's snapshot does not record Status done"

# --- Check 5: fence ---
fence='^(e2e/vitest\.config\.ts$|changelog\.d/S307\.md$|scripts/verify-S307\.sh$)'
while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -qE "$fence" <<<"$f" || bad 5 "outside the fence: $f"
done < <(story_own_changed_files S307 "$BASE" .)
git cat-file -e "$BASE:scripts/verify-S307.sh" 2>/dev/null && bad 5 "scripts/verify-S307.sh existed before S307 (it may only be created)"

report "verify-S307"
exit $?
