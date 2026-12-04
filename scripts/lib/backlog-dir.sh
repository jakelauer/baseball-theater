# Where the backlog's records are (S293), for the shell tools: the shell form of
# scripts/backlog-vault/backlog-dir.ts, which documents the order and gives the same answer (its tests compare the
# two). Sourced, not executed; `backlog_resolve` reads the working directory's checkout.
#
# Order: BT_BACKLOG_DIR holding AUDIT.md; else <main checkout>/.backlog holding AUDIT.md (the main checkout found
# through `git rev-parse --git-common-dir`, so every worktree shares one); else the product tree's own docs/v3/ when
# docs/v3/AUDIT.md is there (today's layout); else none. A folder without AUDIT.md (the backlog repository before
# S294's cut holds only a README) is passed over with one warning naming it, as is one that is the product's own
# repository (inside it, or another clone of it: BT_BACKLOG_DIR=docs/v3, say), which is no separate checkout.
#
# backlog_resolve exports BT_BACKLOG_LAYOUT (separate | inline | none) and BT_BACKLOG_ROOT, _LEDGER, _RECORDS,
# _FRAME, _NOTES, _GIT (the records' repository, for `git -C`), _GIT_DIR, _MAIN_REF (where its published state is
# read), _INDEX, _RUNS and _PENDING (S295: the folders holding a run's state and the owner's questions; read through
# backlog_run_state below). In today's layout they are the product-relative
# paths the tools always used (docs/v3/AUDIT.md, docs/v3/audit, `.`, origin/stage), so every answer is unchanged; in
# the separate layout they are absolute, the records' repository is the backlog checkout read at origin/main, and
# BT_AUDIT_LEDGER (which audit.sh, checks.sh, search.ts, text-records.ts, runs.ts and both debt scripts already
# honour) is exported as <dir>/AUDIT.md unless the caller set it.

# Git's hook variables (S308 AC 5, #919 from B916): git exports them to the hooks it runs (GIT_DIR in a linked
# worktree, every one under .claude/worktrees/; GIT_INDEX_FILE to a commit's), each naming the repository the hook
# runs for, and with them inherited `git -C <folder>` reads that repository whatever the folder (B916: the backlog
# checkout read as the product's). The shell form of scripts/backlog-vault/git-env.ts GIT_HOOK_VARIABLES, the one
# list; git-env.test.ts keeps the two equal.
BT_GIT_HOOK_VARIABLES=(GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX GIT_OBJECT_DIRECTORY GIT_COMMON_DIR GIT_ALTERNATE_OBJECT_DIRECTORIES)

# bt_git_in <dir> <git args…> — git in the repository <dir> is in, with BT_GIT_HOOK_VARIABLES dropped.
bt_git_in() {
  local d="$1" drop=() n
  shift
  for n in "${BT_GIT_HOOK_VARIABLES[@]}"; do drop+=(-u "$n"); done
  env "${drop[@]}" git -C "$d" "$@"
}

# backlog_git <git args…> — git in the records' repository (BT_BACKLOG_GIT: the backlog checkout when separate, the
# product's own `.` today), through bt_git_in. Every tool's `git -C "$BT_BACKLOG_GIT"` goes through it.
backlog_git() { bt_git_in "${BT_BACKLOG_GIT:-.}" "$@"; }

# _bt_git_out <dir> <git args…> — git's trimmed stdout in <dir>, or nothing (status 1) when it fails, through bt_git_in,
# so the repository is always the one <dir> is in (B916, #916).
_bt_git_out() {
  local d="$1"
  shift
  bt_git_in "$d" "$@" 2>/dev/null
}

# _bt_origin <dir> — <dir>'s origin URL as host/owner/repo, lower case (backlog-dir.ts normalizeRemote's rule: the
# scheme and user dropped, and a :<port> only after a scheme, since in the scp-style form, git@host:12345/repo, what
# follows the colon is the path; then a trailing / and .git), so the SSH and HTTPS forms of one repository are
# equal; or nothing.
_bt_origin() {
  local u
  u="$(_bt_git_out "$1" remote get-url origin)" || return 0
  u="$(printf '%s\n' "$u" | tr '[:upper:]' '[:lower:]')"
  case "$u" in
    *://*) printf '%s\n' "$u" | sed -E 's#^[a-z+]+://##; s#^[^@/]+@##; s#^([^/:]+):[0-9]+/#\1/#; s#/+$##; s#\.git$##' ;;
    *) printf '%s\n' "$u" | sed -E 's#^[^@/]+@##; s#^([^/:]+):#\1/#; s#/+$##; s#\.git$##' ;;
  esac
}

# _bt_same_repo <a> <b> — whether two folders are the same repository: both are in git and their common git dirs are
# equal, or both have an origin and the two name one repository (another clone of the product). Two folders outside
# git, whose answers are both empty, are never "the same". A records folder in the product's own repository is no
# separate backlog checkout (S293): the commit helper would push to the product's main.
_bt_same_repo() {
  local a b
  a="$(_bt_git_out "$1" rev-parse --path-format=absolute --git-common-dir)" || a=""
  b="$(_bt_git_out "$2" rev-parse --path-format=absolute --git-common-dir)" || b=""
  [ -n "$a" ] && [ -n "$b" ] && [ "$a" = "$b" ] && return 0
  a="$(_bt_origin "$1")"
  b="$(_bt_origin "$2")"
  [ -n "$a" ] && [ -n "$b" ] && [ "$a" = "$b" ]
}

backlog_resolve() {
  local dir main c what pairs=() git
  main="$(_bt_git_out . rev-parse --path-format=absolute --git-common-dir)" && main="$(dirname "$main")" || main="$(pwd -P)"
  # BT_BACKLOG_DIR is resolved against the working directory, as resolveBacklog resolves it against its root.
  if [ -n "${BT_BACKLOG_DIR:-}" ]; then
    dir="$(cd "$BT_BACKLOG_DIR" 2>/dev/null && pwd -P)" || case "$BT_BACKLOG_DIR" in
      /*) dir="${BT_BACKLOG_DIR%/}" ;;
      *) dir="$(pwd -P)/${BT_BACKLOG_DIR%/}" ;;
    esac
    pairs+=("$dir"$'\t'"BT_BACKLOG_DIR")
  fi
  # A symlinked .backlog is named by its real path, as git names its top level, so backlog_rel strips it.
  if [ -e "$main/.backlog" ]; then
    dir="$(cd "$main/.backlog" 2>/dev/null && pwd -P)" || dir="$main/.backlog"
    pairs+=("$dir"$'\t'"the main checkout's .backlog")
  fi
  BT_BACKLOG_LAYOUT=none
  for c in ${pairs[@]+"${pairs[@]}"}; do
    dir="${c%%$'\t'*}"
    what="${c#*$'\t'}"
    if [ -f "$dir/AUDIT.md" ] && ! _bt_same_repo "$dir" .; then
      git="$(_bt_git_out "$dir" rev-parse --show-toplevel)" || git="$dir"
      BT_BACKLOG_LAYOUT=separate
      BT_BACKLOG_ROOT="$dir"
      BT_BACKLOG_LEDGER="$dir/AUDIT.md"
      BT_BACKLOG_RECORDS="$dir/audit"
      BT_BACKLOG_FRAME="$dir/frame"
      BT_BACKLOG_NOTES="$dir"
      BT_BACKLOG_GIT="$git"
      # Empty for a folder outside git (a grader under `set -e` must survive it; commit.ts refuses it).
      BT_BACKLOG_GIT_DIR="$(_bt_git_out "$git" rev-parse --path-format=absolute --git-common-dir)" || BT_BACKLOG_GIT_DIR=""
      BT_BACKLOG_MAIN_REF=origin/main
      BT_BACKLOG_INDEX="$dir/audit.jsonl"
      BT_BACKLOG_RUNS="$dir/runs"
      BT_BACKLOG_PENDING="$dir/pending"
      : "${BT_AUDIT_LEDGER:=$BT_BACKLOG_LEDGER}"
      export BT_AUDIT_LEDGER
      # Exported as the absolute path it resolved to, so a child that resolves from another folder (reverify_at's
      # worktree) finds the same backlog.
      if [ "$what" = BT_BACKLOG_DIR ]; then
        BT_BACKLOG_DIR="$dir"
        export BT_BACKLOG_DIR
      fi
      break
    fi
    if [ -z "${_BT_BACKLOG_WARNED:-}" ]; then
      if [ -f "$dir/AUDIT.md" ]; then
        echo "backlog: ${what} (${dir}) is the product's own repository (inside it, or another clone of it), so it is passed over (the records' repository is its own checkout)" >&2
      else
        echo "backlog: ${what} (${dir}) holds no AUDIT.md, so it is passed over (the backlog repository before S294's cut holds only a README)" >&2
      fi
    fi
  done
  [ "${#pairs[@]}" -gt 0 ] && _BT_BACKLOG_WARNED=1
  if [ "$BT_BACKLOG_LAYOUT" = none ]; then
    backlog_as_inline
  else
    _bt_export
  fi
}

# backlog_as_inline — set every BT_BACKLOG_* to today's layout's values: the product tree's docs/v3 when
# docs/v3/AUDIT.md is there, else none. backlog_resolve ends here when no separate checkout is found, and a consumer
# calls it (through backlog_for_ledger) when the ledger it reads is not the separate checkout's, so every git
# question about that ledger's records goes to the product repository, as before S293.
backlog_as_inline() {
  local top main
  main="$(_bt_git_out . rev-parse --path-format=absolute --git-common-dir)" && main="$(dirname "$main")" || main="$(pwd -P)"
  top="$(_bt_git_out . rev-parse --show-toplevel)" || top="$(pwd)"
  BT_BACKLOG_MAIN_REF=origin/stage
  if [ -f "$top/docs/v3/AUDIT.md" ]; then
    BT_BACKLOG_LAYOUT=inline
    BT_BACKLOG_ROOT=docs/v3
    BT_BACKLOG_LEDGER=docs/v3/AUDIT.md
    BT_BACKLOG_RECORDS=docs/v3/audit
    BT_BACKLOG_FRAME=docs/v3/backlog/frame
    BT_BACKLOG_NOTES=docs/v3/backlog
    BT_BACKLOG_GIT=.
    BT_BACKLOG_GIT_DIR="$(_bt_git_out "$top" rev-parse --path-format=absolute --git-common-dir)" || BT_BACKLOG_GIT_DIR=""
    BT_BACKLOG_INDEX=docs/v3/audit.jsonl
    BT_BACKLOG_RUNS="$main/.run"
    BT_BACKLOG_PENDING="$main/.pending"
  else
    BT_BACKLOG_LAYOUT=none
    BT_BACKLOG_ROOT="" BT_BACKLOG_LEDGER="" BT_BACKLOG_RECORDS="" BT_BACKLOG_FRAME="" BT_BACKLOG_NOTES=""
    BT_BACKLOG_GIT="" BT_BACKLOG_GIT_DIR="" BT_BACKLOG_INDEX=""
    # Run state isn't a record: with no backlog checkout it stays the container's own, as before S295.
    BT_BACKLOG_RUNS="$main/.run"
    BT_BACKLOG_PENDING="$main/.pending"
  fi
  _bt_export
}

# backlog_for_ledger <ledger> — after backlog_resolve, for a tool reading <ledger> (BT_AUDIT_LEDGER, say): when the
# separate layout was found but <ledger> is not in its checkout's top folder (beside AUDIT.md; a test's or a copy's
# ledger elsewhere), answer as today's layout (backlog_as_inline), so neither the tool's writes nor its git questions
# reach the real backlog. The separate layout holds for AUDIT.md and a V item's VAULT-MIGRATION-AUDIT.md beside it.
# backlog-dir.ts resolveForLedger is its TypeScript form.
backlog_for_ledger() {
  [ "$BT_BACKLOG_LAYOUT" = separate ] || return 0
  [ "$(dirname "$1")" -ef "$BT_BACKLOG_ROOT" ] && return 0
  backlog_as_inline
}

# backlog_grader_env <command…> — run a grader (audit.sh story, reverify_at) with none of the resolver's answers in
# its environment: the BT_BACKLOG_* outputs, and BT_AUDIT_LEDGER when it is the resolved ledger (the resolver
# exports it, AC 1), since a grader's own tests copy the environment into fixtures that would then write into the
# real backlog. A caller's other ledger (BT_AUDIT_LEDGER=docs/v3/VAULT-MIGRATION-AUDIT.md), BT_BACKLOG_DIR and
# BT_BACKLOG_TOOLS stay; a grader that needs the records resolves them again through checks.sh.
backlog_grader_env() {
  local drop=() n
  for n in LAYOUT ROOT LEDGER RECORDS FRAME NOTES GIT GIT_DIR MAIN_REF INDEX RUNS PENDING; do drop+=(-u "BT_BACKLOG_${n}"); done
  if [ -n "${BT_AUDIT_LEDGER:-}" ] && [ -n "${BT_BACKLOG_LEDGER:-}" ] && [ "$BT_AUDIT_LEDGER" -ef "$BT_BACKLOG_LEDGER" ]; then
    drop+=(-u BT_AUDIT_LEDGER)
  fi
  env "${drop[@]}" "$@"
}

# backlog_run_state — after backlog_resolve (and backlog_for_ledger), set and export BT_RUN_COMMITTED (1 when the state
# is committed to the backlog repository), BT_RUN_RUNS, BT_RUN_ENDED, BT_RUN_JOURNAL (the open run's journal, or
# empty), BT_RUN_ID, BT_RUN_FOLDER (the open run's folder, runs/<run id>/, else runs/between/; the flat .run with no
# backlog checkout), BT_RUN_CLAIMS, BT_RUN_REPORTS and BT_RUN_NEEDS_INPUT (pending/needs-input.md), from the folders
# resolved here. The answer is backlog-dir.ts `run-state`'s (its runStateIn), the one implementation, so both forms
# never disagree. It prints, once, a warning for the product checkout's old run state (backlog-dir.ts
# oldStateWarnings), and exports BT_RUN_STATE_WARNED so the tools it runs don't repeat it. Status 2 when it fails.
backlog_run_state() {
  local out line committed=0 tools
  [ "${BT_BACKLOG_LAYOUT:-}" = separate ] && committed=1
  # This file's own backlog-dir.ts (a fixture's copy, a reverify worktree's), whatever the working directory.
  tools="$(cd "$(dirname "${BASH_SOURCE[0]}")/../backlog-vault" && pwd)"
  out="$(node "$tools/backlog-dir.ts" run-state --runs "$BT_BACKLOG_RUNS" --pending "$BT_BACKLOG_PENDING" --committed "$committed")" || return 2
  while IFS= read -r line; do
    case "$line" in
      BT_RUN_*=*)
        printf -v "${line%%=*}" '%s' "${line#*=}"
        export "${line%%=*}"
        ;;
    esac
  done <<<"$out"
  BT_RUN_STATE_WARNED=1
  export BT_RUN_STATE_WARNED
}

_bt_export() {
  export BT_BACKLOG_LAYOUT BT_BACKLOG_ROOT BT_BACKLOG_LEDGER BT_BACKLOG_RECORDS BT_BACKLOG_FRAME BT_BACKLOG_NOTES \
    BT_BACKLOG_GIT BT_BACKLOG_GIT_DIR BT_BACKLOG_MAIN_REF BT_BACKLOG_INDEX BT_BACKLOG_RUNS BT_BACKLOG_PENDING
}

# backlog_print — the resolved paths as backlog-dir.ts `print` prints them, one NAME=value line each.
backlog_print() {
  local n
  for n in LAYOUT ROOT LEDGER RECORDS FRAME NOTES GIT GIT_DIR MAIN_REF INDEX RUNS PENDING; do
    eval "printf 'BT_BACKLOG_%s=%s\n' \"\$n\" \"\${BT_BACKLOG_${n}:-}\""
  done
}

# backlog_rel <path> — a records path relative to the records' repository (`git -C "$BT_BACKLOG_GIT"` reads it so):
# unchanged in today's layout, where both are product-relative; the part under BT_BACKLOG_GIT when separate.
backlog_rel() {
  # With no records' repository (layout none) a path is left as given: the pattern below would strip every leading /.
  [ -n "${BT_BACKLOG_GIT:-}" ] || { printf '%s\n' "$1"; return; }
  [ "$1" = "$BT_BACKLOG_GIT" ] && { echo .; return; }
  case "$1" in
    "$BT_BACKLOG_GIT"/*) printf '%s\n' "${1#"$BT_BACKLOG_GIT"/}" ;;
    *) printf '%s\n' "$1" ;;
  esac
}
