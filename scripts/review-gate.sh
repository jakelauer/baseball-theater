#!/usr/bin/env bash
# Run due reviews on their own (owner, 2026-10-22: "all the different types of reviews
# automatically run whenever they are required and not blocked"). Registered as a
# Claude Code hook in .claude/settings.json (Cursor runs it too); also runnable by hand.
#
#   scripts/review-gate.sh prompt   # UserPromptSubmit: tell the agent, before it acts, what is due
#   scripts/review-gate.sh stop     # Stop: keep the agent going until every due review has run
#
# Due-ness comes from scripts/review-debt.sh (backlog review / design intake) and
# scripts/parity-debt.sh (doc parity), which read committed history only: exit 1 alone means due, and any other
# non-zero exit means the script couldn't read its inputs, a one-line warning in prompt mode (cant_read, below).
# A review whose newest ledger entry is `blocked` with no answers entry after it waits
# for the owner: the gate reports it and never runs it on its own.
# Stays quiet while the working tree is dirty: a story or review is mid-flight, and a
# review must not land in the same commit as other work. In a parallel /run-backlog the main
# checkout stays clean while items build in their own worktrees, so the gate fires then too: its
# instructions say to start the review beside the in-flight items, never to pause them (S156;
# .claude/skills/run-backlog/SKILL.md step 2).
# Loop guard: Stop blocks once per HEAD + due set, whether or not the turn was forced, so a
# turn that ends without committing a review neither spins nor gets the same message again at
# every later turn's end (owner, 2026-11-24: "Do all 6 token savers"). Cursor runs this same
# hook but marks a forced turn with `loop_count` above 0 instead of Claude Code's
# `stop_hook_active: true`, and sets no loop limit on Claude Code hooks (B481), so the guard keys
# on the state file alone, never on either flag.
# Every due review is asked for: the gate no longer scans open pull requests for a review entry waiting to merge
# (S294). The records live in the backlog repository since S294's cut, committed to directly (owner, 2026-12-02:
# "The backlog repo could be just direct commits."), so a review's entry is on the backlog's main as soon as
# scripts/audit.sh writes it, and the debt scripts read it there at once. The one wait left is a doc parity review
# whose FEATURES or INTENT edit is in an open product pull request: its entry is pushed once that merges, so until
# then the review stays due, and the instructions say a review in that state has run.
# With no ledger to read (no backlog checkout through BT_BACKLOG_DIR or the main checkout's .backlog, and no
# BT_AUDIT_LEDGER naming one) the gate says how to clone one and asks for nothing.

set -uo pipefail
mode="${1:-stop}"
[ -t 0 ] || cat >/dev/null # the hook payload; the guard needs none of it
cd "$(dirname "$0")/.." || exit 0

# The resolver's ledger (S293; scripts/lib/backlog-dir.sh): the backlog checkout's (BT_BACKLOG_DIR, or the main
# checkout's .backlog), or docs/v3/AUDIT.md in a tree from before S294's cut.
# shellcheck source=lib/backlog-dir.sh
. scripts/lib/backlog-dir.sh
backlog_resolve 2>/dev/null
LEDGER="${BT_AUDIT_LEDGER:-docs/v3/AUDIT.md}"
# A ledger outside the backlog checkout's top folder (a test's or a copy's) is read as that layout reads it
# (backlog-dir.sh backlog_for_ledger).
backlog_for_ledger "$LEDGER"

# Blocked if the newest review or answers entry of the kind is a blocked review (ledger.ts
# reviewBlocked, the ledger's one parser). A ledger that can't be read counts as blocked, so
# the gate waits for a person rather than running reviews on a broken ledger.
blocked() {
  [ "$(node scripts/backlog-vault/cli.ts --audit "$LEDGER" review-blocked "$1" 2>/dev/null)" != "clear" ]
}

if [ ! -f "$LEDGER" ]; then
  [ "$mode" = "prompt" ] && echo "backlog: no backlog checkout found, so review debt can't be read — run pnpm backlog:clone (or set BT_BACKLOG_DIR)"
  exit 0
fi

# Quiet while either checkout is dirty: a review's hand edits to the backlog checkout (frame/01, the review log) are
# work in flight too. A run's state (runs/, pending/) is left out: it changes between a run's commits all the time
# (S295: committed on every run event), and a run in flight must not silence the gate.
[ -n "$(git status --porcelain 2>/dev/null)" ] && exit 0
# Asked from the backlog folder itself (BT_BACKLOG_ROOT, which may be a subfolder of its repository), so `.` and the
# excludes name its own runs/ and pending/; through _bt_git_out, which drops a hook's GIT_DIR and friends.
[ "$BT_BACKLOG_LAYOUT" = separate ] && [ -n "$(_bt_git_out "$BT_BACKLOG_ROOT" status --porcelain -- . ':(exclude)runs' ':(exclude)pending')" ] && exit 0

# cant_read <review> <status> <output> — a debt script exited neither 0 (not due) nor 1 (due): 2 says it couldn't
# read its inputs (no origin/stage ref since S308, an unreadable ledger, runs journal or turn-cap hits, a usage error).
# That is no review due, so nothing is asked for. Prompt mode says so at once in one line (the gate may exit before the
# instructions below, so a warning kept for later would be lost); Stop mode stays silent on purpose and never blocks,
# since a turn can't fix a missing ref and blocking on it would only spin. Before S308's fix round 1 any non-zero exit
# read as due, so the error text arrived as a review's brief; review-debt.sh's unreadable runs journal or turn-cap hits
# now read as this warning instead of as a due review.
cant_read() {
  [ "$mode" = "prompt" ] || return 0
  local first
  first="$(grep -m1 . <<<"$3")"
  echo "review-gate: $1 debt can't be read: ${first:-exit $2}"
}

todo=()
waiting=()
if blocked backlog; then
  waiting+=("backlog review")
else
  out="$(scripts/review-debt.sh 2>&1)"
  status=$?
  if [ "$status" -eq 1 ]; then
    if grep -q "design intake" <<<"$out"; then
      todo+=("DESIGN INTAKE REVIEW: two independent design-intake-reviewer Agent subagents (each loads .claude/skills/design-intake-review/SKILL.md), which report without editing; then one design-intake-merger subagent, given both reports, merges and applies them and logs with scripts/audit.sh review. Don't read the skill into this context yourself."$'\n'"$out")
    else
      todo+=("BACKLOG REVIEW: one fresh-context backlog-reviewer Agent subagent (it loads .claude/skills/backlog-review/SKILL.md), given this output, runs it, logs with scripts/audit.sh review (pushed to the backlog repository). Don't read the skill into this context yourself."$'\n'"$out")
    fi
  elif [ "$status" -ne 0 ]; then
    cant_read "backlog review" "$status" "$out"
  fi
fi
if blocked parity; then
  waiting+=("doc parity review")
else
  out="$(scripts/parity-debt.sh 2>&1)"
  status=$?
  if [ "$status" -eq 1 ]; then
    todo+=("DOC PARITY REVIEW: one fresh-context doc-parity-reviewer Agent subagent (it loads .claude/skills/doc-parity-review/SKILL.md), given this output, runs it, logs with scripts/audit.sh parity (pushed to the backlog repository). Don't read the skill into this context yourself."$'\n'"$out")
  elif [ "$status" -ne 0 ]; then
    cant_read "doc parity" "$status" "$out"
  fi
fi

wait_note=""
if [ "${#waiting[@]}" -gt 0 ]; then
  wait_note="Blocked, waiting for the owner's answers (do not run it, and do not start a story; in a parallel run the in-flight items still finish): $(IFS=,; echo "${waiting[*]}"). Ask the owner the open questions in its newest review entry: a fragment under the backlog checkout's audit/ (its audit.jsonl indexes them; scripts/backlog-vault/ledger.ts reads them)."
fi

if [ "${#todo[@]}" -eq 0 ]; then
  [ -n "$wait_note" ] && [ "$mode" = "prompt" ] && echo "$wait_note"
  exit 0
fi

body="$(printf '%s\n\n' "${todo[@]}")"
instructions="Review debt is due. Run these reviews now, in this order (CLAUDE.md Agent / loop rules). In a parallel /run-backlog (in-flight items claimed in the run's folder in the backlog repository, runs/<run id>/claims/), each starts at once in its own worktree beside the in-flight items and never pauses them: it edits no in-flight item's note, logs its entry with --in-flight <IDs>, and no new story starts until it is logged (bugs may). Otherwise run it before starting the next story:

${body}
Each review's records and ledger entry are committed and pushed to the backlog repository by scripts/audit.sh (pnpm backlog:commit), and a FEATURES or INTENT edit opens a product pull request that merges before the record citing it is pushed. Run the backlog or design intake review before the doc parity review, and re-run scripts/review-debt.sh and scripts/parity-debt.sh after each one, since one review can make the other due. A doc parity review whose FEATURES or INTENT edit is in an open product pull request has run: don't run it again; wait for that pull request to merge, then push its entry. If a verdict is \`blocked\`, stop and ask the owner its questions.${wait_note:+

$wait_note}"

if [ "$mode" = "prompt" ]; then
  echo "$instructions"
  exit 0
fi

stamp="$(git rev-parse HEAD) $(printf '%s' "$body" | shasum | cut -c1-12)"
state="$(git rev-parse --git-dir)/bt-review-gate"
[ "$(cat "$state" 2>/dev/null)" = "$stamp" ] && exit 0
echo "$stamp" >"$state"
node -e 'process.stdout.write(JSON.stringify({ decision: "block", reason: process.argv[1] }))' "$instructions"
