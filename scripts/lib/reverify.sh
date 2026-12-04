# Re-verify a story at the commit it shipped in (S84; owner, 2026-10-28: a grader
# "would only be expected to succeed against the codebase as of the time of its commit").
# Sourced by scripts/audit.sh and scripts/reverify-all.sh. Sourced, not executed.

# shipping_commit <ledger> <ID> — the commit a story shipped in, from its newest
# completion (or backfill) entry: the entry's `Shipped in` commit when it names one, else
# the commit that added the entry. Empty if none.
#
# Since S156 a new entry is a ledger fragment, its own file in the folder beside the ledger
# named for it in lower case (docs/v3/AUDIT.md → docs/v3/audit/<date>/<stamp>-<ID>-<kind>.md;
# scripts/backlog-vault/ledger.ts fragmentsDirFor), and fragments are always newer than the
# frozen ledger's entries, so the newest `-<ID>-completed` or `-<ID>-backfill` fragment (by
# file name, which is stamp order) wins, and the commit that added it is the first commit
# `git log --diff-filter=A` lists for it. Only with no such fragment is the ledger searched
# as before S156: the first commit whose ledger diff adds the entry's unique `Captured (UTC)`
# stamp. `--reverify` copies this file into old worktrees, where that fallback still works.
#
# Which layout (S293; scripts/lib/backlog-dir.sh): in today's layout the records sit in the product repository, so
# "the commit that added the entry" is asked of it, exactly as before. In the separate layout the records sit in the
# backlog repository, whose commits are never product commits, so the order is: the entry's explicit `Shipped in`
# row (audit.sh story writes one there, as it always did for backfills), then its anchor in the backlog checkout's
# migration/anchors.tsv (an entry written before S294's cut; read through ledger.ts readAnchors, by
# `backlog-dir.ts anchor`), and with neither it exits 1 naming the entry, never guessing.
shipping_commit() {
  local ledger="$1" id="$2" entry shipped stamp dir frag anchor
  # shellcheck source=backlog-dir.sh
  source "${BASH_SOURCE[0]%/*}/backlog-dir.sh" && backlog_resolve
  # A ledger outside the backlog checkout's top folder (beside AUDIT.md; a test's copy elsewhere) is asked as today's
  # layout asks it.
  backlog_for_ledger "$ledger"
  dir="$(dirname "$ledger")/$(basename "$ledger" .md | tr '[:upper:]' '[:lower:]')"
  frag="$(find "$dir" -type f \( -name "*-${id}-completed.md" -o -name "*-${id}-backfill.md" \) 2>/dev/null |
    awk -F/ '{ print $NF "\t" $0 }' | LC_ALL=C sort | tail -1 | cut -f2)"
  if [ -n "$frag" ]; then
    shipped="$(grep -m1 '^| Shipped in |' "$frag" | grep -oE '`[0-9a-f]{7,40}`' | head -1 | tr -d '`')"
    if [ -n "$shipped" ]; then
      git rev-parse --short "$shipped" 2>/dev/null
      return 0
    fi
    if [ "$BT_BACKLOG_LAYOUT" = separate ]; then
      anchor="$(_bt_anchor "${frag#"$BT_BACKLOG_ROOT"/}")"
      [ -n "$anchor" ] && { git rev-parse --short "$anchor" 2>/dev/null; return 0; }
      echo "shipping_commit: ${frag} names no Shipped in commit and has no anchor in ${BT_BACKLOG_ROOT}/migration/anchors.tsv" >&2
      return 1
    fi
    backlog_git log --diff-filter=A --format=%h -- "$(backlog_rel "$frag")" | tail -1
    return 0
  fi
  entry="$(awk -v id="$id" '
    $0 ~ "^## [0-9-]+ — " id " (completed|verified \\(backfill\\))$" { buf=""; f=1 }
    f && /^---$/ { last=buf; f=0 }
    f { buf = buf $0 "\n" }
    END { if (f) last=buf; printf "%s", last }' "$ledger")"
  [ -n "$entry" ] || return 0
  shipped="$(printf '%s' "$entry" | grep -m1 '^| Shipped in |' | grep -oE '`[0-9a-f]{7,40}`' | head -1 | tr -d '`')"
  if [ -n "$shipped" ]; then
    git rev-parse --short "$shipped" 2>/dev/null
    return 0
  fi
  stamp="$(printf '%s' "$entry" | grep -m1 '^| Captured (UTC) |' | grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]+Z')"
  [ -n "$stamp" ] || return 0
  if [ "$BT_BACKLOG_LAYOUT" = separate ]; then
    anchor="$(_bt_anchor "$(basename "$ledger")#${stamp}")"
    [ -n "$anchor" ] && { git rev-parse --short "$anchor" 2>/dev/null; return 0; }
    echo "shipping_commit: ${id}'s entry in ${ledger} (Captured ${stamp}) names no Shipped in commit and has no anchor in ${BT_BACKLOG_ROOT}/migration/anchors.tsv" >&2
    return 1
  fi
  backlog_git log --reverse --format=%h -S "$stamp" -- "$(backlog_rel "$ledger")" | head -1
}

# _bt_anchor <key> — the product commit migration/anchors.tsv names for <key>, through ledger.ts readAnchors (the
# one reader). In an old worktree (`reverify_at`) today's tools are found through BT_BACKLOG_TOOLS.
_bt_anchor() {
  node "${BT_BACKLOG_TOOLS:-${BASH_SOURCE[0]%/*}/../backlog-vault}/backlog-dir.ts" anchor "$1" 2>/dev/null
}

# reverify_at <sha> <grader> <log> — run today's <grader> (with today's
# scripts/lib/checks.sh and this file, which story_tip reads) in a temporary worktree checked out at <sha>; output to <log>.
# Installs dependencies offline with husky off (it would rewrite the shared git config)
# unless BT_REVERIFY_NO_INSTALL is set. The worktree is removed on every exit path.
# Returns the grader's exit code (97 if the worktree could not be made). The grader runs without the resolver's answers
# in its environment (backlog-dir.sh backlog_grader_env, S293): an old grader's old tests copy it into fixtures.
reverify_at() {
  local sha="$1" grader="$2" log="$3" name
  name="$(basename "$grader")"
  # shellcheck source=backlog-dir.sh
  source "${BASH_SOURCE[0]%/*}/backlog-dir.sh"
  (
    root="$(mktemp -d)"
    wt="$root/wt"
    cleanup() {
      git worktree remove --force "$wt" >/dev/null 2>&1
      rm -rf "$root"
      git worktree prune >/dev/null 2>&1
    }
    trap cleanup EXIT
    git worktree add --detach "$wt" "$sha" >/dev/null 2>&1 || exit 97
    mkdir -p "$wt/scripts/lib"
    cp "$grader" "$wt/scripts/$name"
    cp scripts/lib/checks.sh "$wt/scripts/lib/checks.sh"
    cp scripts/lib/reverify.sh "$wt/scripts/lib/reverify.sh"
    # S293: the resolver beside them, and today's tools for the anchors (the worktree's own may predate both).
    cp scripts/lib/backlog-dir.sh "$wt/scripts/lib/backlog-dir.sh"
    export BT_BACKLOG_TOOLS="$PWD/scripts/backlog-vault"
    : >"$log"
    if [ -f "$wt/pnpm-lock.yaml" ] && [ -z "${BT_REVERIFY_NO_INSTALL:-}" ]; then
      (cd "$wt" && HUSKY=0 pnpm install --frozen-lockfile --offline >"$root/install.log" 2>&1) ||
        { echo "reverify: pnpm install --offline failed at $sha:" >>"$log"; tail -5 "$root/install.log" >>"$log"; }
    fi
    (cd "$wt" && backlog_grader_env bash "scripts/$name") >>"$log" 2>&1
  )
}
