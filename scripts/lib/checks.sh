#!/usr/bin/env bash
# Shared check bookkeeping for the `scripts/verify-<ID>.sh` graders.
#
# Graders used to print only failures, so a passing run left no record of what
# was actually checked. Each grader now declares its checks up front with
# `check <id> "<description>"`, calls `bad <id> "<reason>"` on failure, and ends
# with `report`, which prints one PASS/FAIL line per declared check. That output
# is what `scripts/audit.sh` captures into the story's ledger fragment,
# `docs/v3/audit/<date>/<stamp>-<ID>-<kind>.md`.
#
# Sourced, not executed. The grader owns `cd` and its own exit.

# Parallel arrays indexed by check id (bash 3.2 on macOS has no assoc arrays).
CHECK_DESC=()
CHECK_FAIL=()
CHECK_ORDER=()
fail=0

# check <id> <description> — declare a check so it is reported even when it passes.
check() {
  CHECK_DESC[$1]="$2"
  CHECK_FAIL[$1]=0
  CHECK_ORDER+=("$1")
}

# bad <id> <reason> — record a failure against a declared check.
bad() {
  CHECK_FAIL[$1]=1
  fail=1
  echo "FAIL check $1: $2"
}

# report <grader-id> — per-check results plus a machine-readable tally.
# Returns the grader's intended exit status.
report() {
  local grader="$1"
  local id status passed=0 failed=0

  echo
  echo "--- ${grader} check results ---"
  for id in "${CHECK_ORDER[@]}"; do
    if [ "${CHECK_FAIL[$id]:-0}" -eq 0 ]; then
      status="PASS"
      passed=$((passed + 1))
    else
      status="FAIL"
      failed=$((failed + 1))
    fi
    echo "check ${id} ${status}: ${CHECK_DESC[$id]}"
  done

  echo "--- ${grader}: ${passed}/$((passed + failed)) checks passed ---"
  if [ "$fail" -eq 0 ]; then
    echo "${grader}: all checks passed"
  fi
  return "$fail"
}

# --- A grader proves its own story (S84; owner, 2026-10-28) --------------------------
# A grader is a commit-time proof: its "this story didn't change X" checks look only at
# the story's own commits, so a later story that legitimately changes X can't turn it
# red. Before the story is committed that is <base> → the working tree; once shipped it
# is <base> → the story's shipping commit, wherever the grader runs. Checks that must
# hold forever are laws (docs/v3/LAWS.md), run by `pnpm verify`, not by graders.

# story_tip <ID> — the story's shipping commit, or nothing while it is unshipped. One
# lookup with `audit.sh --reverify` (S88; owner, 2026-10-29: "Yes"): shipping_commit
# reads the ledger, so how a commit is worded never moves it. Before the completion
# entry is committed it is empty, and the story_* helpers fall back to the working tree.
#
# The ledger is the resolver's (S293; scripts/lib/backlog-dir.sh): docs/v3/AUDIT.md in today's layout, exactly as
# before, or the backlog checkout's AUDIT.md in the separate layout (VAULT-MIGRATION-AUDIT.md beside it for a V item).
story_tip() {
  local ledger
  # Resolved in the caller's shell, so a warning about a folder passed over is printed once, not once a call.
  # shellcheck source=backlog-dir.sh
  source "${BASH_SOURCE[0]%/*}/backlog-dir.sh" && backlog_resolve
  (
    [ -n "$BT_BACKLOG_ROOT" ] || exit 0
    ledger="${BT_BACKLOG_ROOT}/AUDIT.md"
    case "$1" in V*) ledger="${BT_BACKLOG_ROOT}/VAULT-MIGRATION-AUDIT.md" ;; esac
    [ -f "$ledger" ] || exit 0
    # shellcheck source=reverify.sh
    source "${BASH_SOURCE[0]%/*}/reverify.sh" && shipping_commit "$ledger" "$1"
  )
}

# story_diff <ID> <base> [git diff options…] [-- <paths>…] — `git diff` over the story's own changes.
# Paths print as themselves (core.quotepath=false): git's default quotes and escapes any name
# with a non-ASCII character ("…\342\200\224…" for an em dash), which no fence pattern like
# `^docs/v3/backlog/` can match (#87).
story_diff() {
  local id="$1" base="$2" tip opts=() paths=()
  shift 2
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do opts+=("$1"); shift; done
  [ "${1:-}" = "--" ] && { shift; paths=("$@"); }
  tip="$(story_tip "$id")"
  if [ -n "$tip" ]; then
    git -c core.quotepath=false diff ${opts[@]+"${opts[@]}"} "$base" "$tip" -- ${paths[@]+"${paths[@]}"}
  else
    git -c core.quotepath=false diff ${opts[@]+"${opts[@]}"} "$base" -- ${paths[@]+"${paths[@]}"}
  fi
}

# story_changed_files <ID> <base> <paths>… — files the story added or edited under <paths>
# (its own diff, plus untracked files while it is unshipped), each named as itself even when it
# has a non-ASCII character (#87; see story_diff).
story_changed_files() {
  local id="$1" base="$2"
  shift 2
  {
    story_diff "$id" "$base" --name-only -- "$@"
    [ -z "$(story_tip "$id")" ] && git -c core.quotepath=false ls-files --others --exclude-standard -- "$@"
  } | sort -u
}

# story_own_diff <ID> <base> [git diff options…] [-- <paths>…] — the diffs of the story's own
# commits only (S156 AC 11): each first-parent, non-merge commit between <base> and the tip
# (`git log --first-parent --no-merges`), oldest first, plus the working tree against HEAD (its
# untracked files as new files, _own_worktree_diff) while the story is unshipped. A merge from
# `stage` is a merge commit, so the files it brings in are never the story's; the merge carries
# only its conflict resolutions, which this leaves out too. Graders written after S156 use it (and
# story_own_changed_files) instead of story_diff, whose two-tree diff counts a merged-in story's
# files as this one's; story_diff stays as it was, since frozen graders' --reverify sources today's
# checks.sh. Options go to `git log`, so a file two commits touch is listed once per commit
# (`--numstat` gives a line each); assumes the branch's own commits are on its first-parent line,
# so a worker's branch is folded in by fast-forward or cherry-pick, never by a merge commit.
story_own_diff() {
  local id="$1" base="$2" tip opts=() paths=()
  shift 2
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do opts+=("$1"); shift; done
  [ "${1:-}" = "--" ] && { shift; paths=("$@"); }
  tip="$(story_tip "$id")"
  # `git log` prints no patch unless asked, while `git diff` (story_diff) does: with no output-format option,
  # ask for the patch, so a caller grepping the story's own diff sees its lines as it would story_diff's. Any
  # option that chooses the output (a stat, names, raw, no patch, a patch with its context) counts as one.
  local logopts=("${opts[@]+"${opts[@]}"}") o fmt=""
  for o in ${opts[@]+"${opts[@]}"}; do
    case "$o" in
      --numstat | --name-only | --name-status | --stat | --stat=* | --shortstat | --dirstat | --dirstat=* | \
        --summary | --compact-summary | --raw | -s | --no-patch | -p | -u | --patch | --patch-with-stat | \
        --patch-with-raw | -U* | --unified | --unified=*) fmt=1 ;;
    esac
  done
  [ -z "$fmt" ] && logopts+=(-p)
  git -c core.quotepath=false log --first-parent --no-merges --reverse --format= ${logopts[@]+"${logopts[@]}"} "$base..${tip:-HEAD}" -- ${paths[@]+"${paths[@]}"}
  [ -z "$tip" ] && _own_worktree_diff ${opts[@]+"${opts[@]}"} -- ${paths[@]+"${paths[@]}"}
  return 0
}

# _own_worktree_diff [git diff options…] -- [<paths>…] — the unshipped story's working tree against HEAD, its
# untracked, non-ignored files under <paths> included as new files (S308 AC 3): a grader run before the commit that
# greps the story's own diff saw an edit but not a new file (S223's new test file), while story_own_changed_files
# already named it. The new files are marked intent-to-add (`git add -N`) in a copy of the index, which `git diff HEAD`
# then shows as new files in every format (a patch, `--name-only` naming each once, `--numstat`); the real index is
# never touched. With no index to copy (a repository with no commit) it is the plain working-tree diff.
_own_worktree_diff() {
  local opts=() paths=() idx
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do opts+=("$1"); shift; done
  [ "${1:-}" = "--" ] && { shift; paths=("$@"); }
  idx="$(mktemp "${TMPDIR:-/tmp}/own-index.XXXXXX")" || return 0
  if cp "$(git rev-parse --git-path index)" "$idx" 2>/dev/null; then
    git ls-files -z --others --exclude-standard -- ${paths[@]+"${paths[@]}"} |
      GIT_INDEX_FILE="$idx" xargs -0 git add --intent-to-add -- >/dev/null 2>&1
    GIT_INDEX_FILE="$idx" git -c core.quotepath=false diff ${opts[@]+"${opts[@]}"} HEAD -- ${paths[@]+"${paths[@]}"}
  else
    git -c core.quotepath=false diff ${opts[@]+"${opts[@]}"} HEAD -- ${paths[@]+"${paths[@]}"}
  fi
  rm -f "$idx"
  return 0
}

# has_match [grep options…] <pattern> — true when the text on stdin matches, as `grep -q` would say, for a grader or
# test running under `set -o pipefail` (S308 AC 4; docs/v3/LOOP.md §7 checklist item 38). `… | grep -q` fails at
# random there: grep -q exits at its first match, the command still writing into the pipe dies of SIGPIPE, and
# pipefail reports the pipeline failed though the text matched (S108's grader failed this way 27 times in 300 runs).
# This reads the whole of stdin first, so the writer always finishes, then matches the captured text through a
# here-string, which bash writes in full before grep reads it. Use `… | has_match -F foo` or `has_match -E 'x' <file`.
# Empty stdin is no match, as grep -q answers with or without -v: a here-string would hand grep one blank line, which
# `-E '^$'` or `-v x` would match. `$(cat)` drops trailing newlines, so input of blank lines only counts as empty too.
has_match() {
  local text
  text="$(cat)"
  [ -n "$text" ] || return 1
  grep -q "$@" <<<"$text"
}

# story_own_changed_files <ID> <base> <paths>… — files the story's own commits added or edited
# under <paths> (story_own_diff), plus untracked files while it is unshipped, each named as itself.
story_own_changed_files() {
  local id="$1" base="$2"
  shift 2
  {
    story_own_diff "$id" "$base" --name-only -- "$@"
    [ -z "$(story_tip "$id")" ] && git -c core.quotepath=false ls-files --others --exclude-standard -- "$@"
  } | grep -v '^$' | sort -u
}

# story_snapshot_file <ID> — the story's newest ship-time snapshot fragment (S164), or nothing.
# `audit.sh story` writes it before it runs the grader, so the grader always finds its own. Newest is last by file
# name, then by the whole path: the shell form of text-records.ts newestSnapshots, the one rule (S308 AC 6, #920;
# newest-snapshot.test.ts holds the two to the same pick).
story_snapshot_file() {
  # The fragments folder beside the ledger audit.sh writes (`BT_AUDIT_LEDGER`'s lower-case sibling): in the
  # separate layout the resolver exports BT_AUDIT_LEDGER as the backlog checkout's (S293), so its audit/ is read.
  local ledger
  # shellcheck source=backlog-dir.sh
  [ -n "${BT_AUDIT_LEDGER:-}" ] || { source "${BASH_SOURCE[0]%/*}/backlog-dir.sh" && backlog_resolve; }
  ledger="${BT_AUDIT_LEDGER:-docs/v3/AUDIT.md}"
  find "$(dirname "$ledger")/$(basename "$ledger" .md | tr '[:upper:]' '[:lower:]')" -type f -name "*-$1-snapshot.md" 2>/dev/null | awk -F/ '{ print $NF "\t" $0 }' | LC_ALL=C sort | tail -1 | cut -f2
}

# story_snapshot <ID> — the story's text as it shipped: its newest snapshot's body, byte-exact
# (S164 AC 5). Fails (exit 1, nothing printed) when there is no snapshot or its body doesn't hash to
# the SHA-256 the snapshot states. Graders written after S164 read a story's text here, never from
# the network or the issue cache, so they prove the same thing wherever and whenever they run.
story_snapshot() {
  local f
  f="$(story_snapshot_file "$1")"
  [ -n "$f" ] || return 1
  node "${BASH_SOURCE[0]%/*}/../backlog-vault/text-records.ts" body "$f" 2>/dev/null
}

# story_snapshot_status <ID> — the status the story ships with, from its newest snapshot (`done`,
# written by `audit.sh story`), or nothing when it has none. Its passing grader and pnpm verify are
# what make the story done; GitHub's label follows after the merge.
story_snapshot_status() {
  local f
  f="$(story_snapshot_file "$1")"
  [ -n "$f" ] || return 0
  grep -m1 '^| Status | `' "$f" | sed -E 's/^\| Status \| `([^`]*)`.*$/\1/'
}
