#!/usr/bin/env bash
# Grader for story S308 — six fixes to the backlog's own tooling: a run stops at N, the debt scripts read what has
# landed on origin/stage, story_own_diff sees untracked files, one helper for a pipe into grep -q under pipefail, one list of
# git's hook variables (#919) and one "newest snapshot" rule (#920). A commit-time proof of this story (S84).
# Contract: frame note 00, "Verify-script contract" (docs/v3/backlog/frame/). No network: every test runs against
# temporary repositories. No writes outside /tmp. Does its own checking (never `pnpm verify`, which
# `scripts/audit.sh story` runs and records for AC 7); runs only the story's own Vitest files below, by path.
#
# It uses the helper AC 4 adds (has_match) and never pipes into `grep -q` itself; before the helper exists every
# check that calls it fails, which is the red run rule 9 asks for.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: a run stops at N: claim and run event item-start refuse a new item once N have started, changing nothing; a started or carried-over item is still accepted; runs.ts progress prints 'started X of N' (its 'S308 AC 1' tests in claims.test.ts and runs.test.ts are present and pass)"
check 2 "AC 2: parity-debt.sh and review-debt.sh's ceiling read origin/stage, never HEAD, and fail naming a missing origin/stage; its 'S308 AC 2' tests are present and pass"
check 3 "AC 3: story_own_diff prints untracked files while the story has no tip (a new-file patch, the name once with --name-only) and leaves them out once it has one; its 'S308 AC 3' tests in checks-own.test.ts are present and pass"
check 4 "AC 4: checks.sh defines has_match, commented with why, which passes 200 of 200 runs under set -euo pipefail (its 'S308 AC 4' tests are present and pass); this grader has no pipe into grep -q"
check 5 "AC 5: one TypeScript and one shell list of git's hook variables, equal; pre-commit-tests.ts, backlog-dir.ts, claims.ts and _bt_git_out use them, every git -C \"\$BT_BACKLOG_GIT\" in scripts/lib/ and audit.sh goes through the shell form, and no other hand-written list is left; its 'S308 AC 5' tests are present and pass"
check 6 "AC 6: text-records.ts exports newestSnapshots, which cli.ts (recordedTextProblems) and doc-index.ts (recordedTexts) call with no inline copy; its 'S308 AC 6' test (the same pick as story_snapshot_file) is present and passes"
check 7 "AC 8 and the fence: no file outside scripts/backlog-vault/, scripts/lib/, scripts/parity-debt.sh, scripts/review-debt.sh, scripts/review-gate.sh, scripts/audit.sh, changelog.d/S308.md and the grader; no other grader changed; S308's snapshot records done"

# The stage commit S308 is cut from.
BASE=2c6fe304d68946e1025191ebd65623d96fd6618d

TMP="$(mktemp -d /tmp/verify-S308.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
VAULT=scripts/backlog-vault

story_own_changed_files S308 "$BASE" . >"$TMP/changed"

# This grader's own rule (AC 4): a pipe into `grep -q` is never written here. The pattern is built so the line
# naming it doesn't match itself.
self_pipe="$(grep -nE '[|][[:space:]]*grep[[:space:]]+(-[a-zA-Z]*q|--quiet)' "$0" || true)"

# --- The story's own tests, run once (the 60-second budget), each file named by path ---
TESTS=(./claims.test.ts ./runs.test.ts ./debt-landed.test.ts ./checks-own.test.ts ./checks-match.test.ts ./git-env.test.ts ./newest-snapshot.test.ts)
have=()
for t in "${TESTS[@]}"; do [ -f "$VAULT/$t" ] && have+=("$t"); done
if [ "${#have[@]}" -gt 0 ]; then
	(cd "$VAULT" && GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 pnpm exec vitest run "${have[@]}" -t "S308 AC" --reporter=json --outputFile="$TMP/vault.json" >"$TMP/vault.log" 2>&1) ||
		echo "note: a test failed or did not run (see each check)"
fi
[ -f "$TMP/vault.json" ] && node -e '
	const r = require(process.argv[1]);
	for (const a of r.testResults.flatMap((t) => t.assertionResults)) console.log(`${a.status}\t${a.fullName.replace(/\n/g, " ")}`);
' "$TMP/vault.json" >"$TMP/results.tsv"

# want_passed <check> <file> <title> — the test is written in <file> under that title, it ran, and it passed.
# AC 4's bare-form half may be skipped (the AC allows it when the machine can't make it fail): pass `skip-ok`.
want_passed() {
	local id="$1" file="$2" title="$3" ok="${4:-}" status
	if ! has_match -F -- "$title" <"$VAULT/$file" 2>/dev/null; then
		bad "$id" "$VAULT/$file has no test named '$title'"
		return
	fi
	[ -f "$TMP/results.tsv" ] || { bad "$id" "the tests did not run; '$title' not proven"; return; }
	status="$(awk -F'\t' -v t="$title" 'index($2, t) { print $1; exit }' "$TMP/results.tsv")"
	case "$status" in
		passed) ;;
		skipped | pending) [ "$ok" = skip-ok ] || bad "$id" "'$title' was skipped" ;;
		"") bad "$id" "'$title' did not run" ;;
		*) bad "$id" "'$title' $status" ;;
	esac
}
# code_lines <file> — the file's lines with whole-line comments dropped (#, //, /** … */ bodies).
code_lines() { grep -vE '^[[:space:]]*(#|//|\*|/\*\*)' "$1" 2>/dev/null; }

# --- Check 1: AC 1: a run stops at N ---
want_passed 1 claims.test.ts "S308 AC 1: at N started, claim and run event item-start of a new item exit 1, change no file and say the run has started N of N"
want_passed 1 claims.test.ts "S308 AC 1: at N, an item already started is accepted (a resume after a park, a repeated claim or item-start), and an item no item-start names does not count"
want_passed 1 runs.test.ts "S308 AC 1: runs.ts progress prints started X of N"

# --- Check 2: AC 2: the debt scripts read what has landed ---
code_lines scripts/parity-debt.sh | has_match -wE 'HEAD' && bad 2 "scripts/parity-debt.sh still reads HEAD: $(code_lines scripts/parity-debt.sh | grep -nwE 'HEAD' | head -3 | tr '\n' ' ')"
ceiling="$(awk '/^ceiling_changes\(\)/,/^}/' scripts/lib/story-notes.sh; awk '/^in_run_state\(\)/,/^}/' scripts/lib/story-notes.sh)"
[ -n "$ceiling" ] || bad 2 "scripts/lib/story-notes.sh has no ceiling_changes or in_run_state"
printf '%s\n' "$ceiling" | grep -vE '^[[:space:]]*#' | has_match -wE 'HEAD' && bad 2 "the ceiling (ceiling_changes, in_run_state) still reads HEAD"
has_match -F 'origin/stage' <scripts/lib/story-notes.sh || bad 2 "scripts/lib/story-notes.sh names no origin/stage"
want_passed 2 debt-landed.test.ts "S308 AC 2: a session branch's unlanded commit is no parity event and no ceiling change until it is on origin/stage"
want_passed 2 debt-landed.test.ts "S308 AC 2: with no origin/stage ref parity-debt.sh and review-debt.sh's ceiling fail naming it, and review-debt.sh outside a run still runs"

# --- Check 3: AC 3: story_own_diff sees untracked files ---
want_passed 3 checks-own.test.ts "S308 AC 3: with no tip, story_own_diff prints an untracked file as a new-file patch and names it once with --name-only"
want_passed 3 checks-own.test.ts "S308 AC 3: once the story has a tip, story_own_diff leaves untracked files out"

# --- Check 4: AC 4: one helper for grep -q under pipefail ---
if declare -F has_match >/dev/null; then
	# Its comment, the lines just above its definition, says why.
	why="$(awk '/^has_match\(\)/ { print buf; exit } /^#/ { buf = buf $0 "\n"; next } { buf = "" }' scripts/lib/checks.sh)"
	has_match -F 'pipefail' <<<"$why" && has_match -iE 'SIGPIPE' <<<"$why" || bad 4 "has_match's comment does not say why (pipefail, SIGPIPE)"
else
	bad 4 "scripts/lib/checks.sh defines no has_match"
fi
want_passed 4 checks-match.test.ts "S308 AC 4: has_match passes 200 of 200 runs under set -euo pipefail on output far larger than a pipe buffer"
want_passed 4 checks-match.test.ts "S308 AC 4: the bare pipe into grep -q fails at least once in 200 runs" skip-ok
[ -z "$self_pipe" ] || bad 4 "scripts/verify-S308.sh pipes into grep -q: $self_pipe"

# --- Check 5: AC 5: one list of git's hook variables ---
has_match -E '^export const GIT_HOOK_VARIABLES' <"$VAULT/git-env.ts" 2>/dev/null || bad 5 "$VAULT/git-env.ts exports no GIT_HOOK_VARIABLES"
has_match -E '^BT_GIT_HOOK_VARIABLES=\(' <scripts/lib/backlog-dir.sh || bad 5 "scripts/lib/backlog-dir.sh defines no BT_GIT_HOOK_VARIABLES list"
for f in pre-commit-tests.ts backlog-dir.ts claims.ts; do
	has_match -F './git-env.ts' <"$VAULT/$f" || bad 5 "$VAULT/$f does not import git-env.ts"
done
for fn in gitOut pullBacklog cloneBacklog; do
	body="$(awk -v fn="$fn" '$0 ~ "function " fn "\\(" { on = 1 } on { print } on && /^}/ { exit }' "$VAULT/backlog-dir.ts")"
	has_match -E 'withoutHookGit|GIT_HOOK_VARIABLES' <<<"$body" || bad 5 "backlog-dir.ts $fn does not drop git's hook variables through git-env.ts"
done
awk '/^_bt_git_out\(\)/,/^}/' scripts/lib/backlog-dir.sh | has_match -F 'bt_git_in' || bad 5 "_bt_git_out does not go through bt_git_in"
for f in scripts/lib/*.sh scripts/audit.sh; do
	raw="$(code_lines "$f" | grep -nE 'git -C "\$\{?BT_BACKLOG_GIT' || true)"
	[ -z "$raw" ] || bad 5 "$f still runs git -C \"\$BT_BACKLOG_GIT\" itself: $(head -c 200 <<<"$raw")"
done
# A hand-written list: code (not a comment) that deletes, unsets or quotes one of the variables, outside the two lists.
lists="$(grep -rnE --include='*.ts' --include='*.sh' --include='*.mjs' --include='*.js' \
	'delete [A-Za-z_.]*\.GIT_(DIR|WORK_TREE|INDEX_FILE)|-u GIT_(DIR|WORK_TREE|INDEX_FILE)|"GIT_(DIR|WORK_TREE|INDEX_FILE|PREFIX|COMMON_DIR)"' scripts 2>/dev/null |
	grep -vE '\.test\.ts:|^scripts/backlog-vault/git-env\.ts:|^scripts/verify-[A-Z][0-9]+\.sh:' || true)"
[ -z "$lists" ] || bad 5 "a hand-written list of git's hook variables is left: $(head -c 300 <<<"$lists")"
want_passed 5 git-env.test.ts "S308 AC 5: the TypeScript and shell lists of git's hook variables are equal"
want_passed 5 git-env.test.ts "S308 AC 5: a backlog read with GIT_DIR set to another repository reads the backlog's"

# --- Check 6: AC 6: one newest-snapshot rule ---
has_match -E '^export function newestSnapshots\(' <"$VAULT/text-records.ts" || bad 6 "text-records.ts exports no newestSnapshots"
for pair in "cli.ts:recordedTextProblems" "doc-index.ts:recordedTexts"; do
	f="${pair%%:*}" fn="${pair#*:}"
	body="$(awk -v fn="$fn" '$0 ~ "function " fn "\\(" { on = 1 } on { print } on && /^}/ { exit }' "$VAULT/$f")"
	has_match -F 'newestSnapshots(' <<<"$body" || bad 6 "$f $fn does not call newestSnapshots"
	has_match -F 'kind === "snapshot"' <<<"$body" && bad 6 "$f $fn still picks snapshots inline"
done
want_passed 6 newest-snapshot.test.ts "S308 AC 6: newestSnapshots and story_snapshot_file pick the same snapshot for each story"

# --- Check 7: AC 8 and the fence ---
# scripts/review-gate.sh joined the fence before S308 shipped (coordinator, rule 7: fix round 1's real finding is a
# regression S308 caused in review-gate.sh's reading of the debt scripts' new exit 2); its test,
# scripts/backlog-vault/review-gate.test.ts, was already inside it.
outside="$(grep -vE '^(scripts/backlog-vault/|scripts/lib/|scripts/parity-debt\.sh$|scripts/review-debt\.sh$|scripts/review-gate\.sh$|scripts/audit\.sh$|scripts/verify-S308\.sh$|changelog\.d/S308\.md$)' "$TMP/changed" | grep -v '^$' || true)"
[ -z "$outside" ] || bad 7 "files outside the fence: $(tr '\n' ' ' <<<"$outside")"
graders="$(grep -E '^scripts/verify-[A-Z][0-9]+\.sh$' "$TMP/changed" | grep -vxF scripts/verify-S308.sh || true)"
[ -z "$graders" ] || bad 7 "other graders changed: $(tr '\n' ' ' <<<"$graders")"
has_match -xF scripts/verify-S308.sh <"$TMP/changed" || bad 7 "scripts/verify-S308.sh is not among S308's own files"
[ "$(story_snapshot_status S308)" = "done" ] || bad 7 "S308's snapshot does not record done (scripts/audit.sh story S308 writes it)"

report "verify-S308"
exit $?
