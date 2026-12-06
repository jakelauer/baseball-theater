# Symphony and Claude Code review pilot

Symphony dispatches an isolated worker and hands a verified commit to Baseball Theater's review planner. The planner chooses the independent lanes. The saved Claude workflow runs one lane and produces a structured handback. The bridge owns the pin, the verification check, and the review receipts. It ends at `complete`, `pending`, or `changes-requested`. The pilot can also be operated with a local commit and the same handoff.

## Reproduce offline

Use the [Symphony reference](https://github.com/openai/symphony/tree/be10a1b79df723d6d7612b5651c8522704dafb2e/elixir) at revision `be10a1b79df723d6d7612b5651c8522704dafb2e` with Elixir 1.19.5 and OTP 28. Build its dependencies as directed upstream. The fixture uses Symphony's memory tracker and a local Codex app-server fixture. Both run without tracker or model credentials. The mock Claude adapter executes the saved workflow with a fixture implementation of `agent()`.

From the product checkout:

```sh
export BT_PILOT_TOOLS="$PWD/scripts/claude-review"
export BT_PILOT_DIR="$(mktemp -d)"
export BT_PILOT_WORKSPACES="$BT_PILOT_DIR/workspaces"
printf '%s\n' 'Review the disposable fixture change.' > "$BT_PILOT_DIR/task.md"
```

From the pinned Symphony checkout's `elixir` directory:

```sh
MIX_ENV=prod mix run --no-start "$BT_PILOT_TOOLS/symphony/demo.exs"
```

The worker fixture makes a clean commit in `$BT_PILOT_WORKSPACES/PILOT-1`. Symphony runs the configured hook when the attempt ends. The hook requires the worker's successful completion marker to match the checked-out head. The bridge runs `git diff --check` and publishes a fixture-marked handoff. Set `BT_PILOT_WORKER_FAIL=1` and use a fresh pilot directory to exercise the failure path.

## Control the run

```sh
pilot() {
  python3 "$BT_PILOT_TOOLS/pilot.py" --repo "$BT_PILOT_WORKSPACES/PILOT-1" \
    --handoff "$BT_PILOT_DIR/handoff.json" "$@"
}

pilot status
pilot run --fixtures "$BT_PILOT_TOOLS/symphony/responses" --max-lanes 1
pilot status
pilot run --fixtures "$BT_PILOT_TOOLS/symphony/responses" --max-lanes 1
pilot status
```

The first run saves one completed lane. The second run uses the same handoff and starts only the unfinished lane. Ctrl+C stops a run. A lane interrupted before its receipt was written can be attempted again. A third run after both receipts are saved launches zero lanes. A per-plan lock prevents concurrent fixture dispatch. The fixture command accepts only a disposable Git checkout without remotes. It cannot produce receipts for a full-verification handoff.

## Native Claude Code trial

The first real trial uses a handoff you prepare after verifying a clean, disposable worktree. Install and sign in to the official Claude Code client on the machine running the reviewers. Check your subscription login and that metered extra usage is disabled before starting an inference trial. The pilot never handles account tokens. [Anthropic authentication](https://code.claude.com/docs/en/authentication) · [Subscription billing](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan)

1. Point the `pilot` helper at the clean, trusted item worktree. Run `pilot prepare --base "$BASE_SHA" --head "$HEAD_SHA" --task "$TASK_FILE"`. The bridge runs `pnpm verify --all`, checks the head before and after the gate, checks the verifier's exact tree stamp, and hashes the task text. The same handoff revalidates that evidence on retry.
2. Run `pilot next` to get the next `workflow_args` object. Run the named `/bt-review-lane` workflow in your signed-in Claude Code session with that object as its input. Start from the trusted coordinator checkout so its saved workflow and instructions are used. Limit the session to the named Workflow tool and the read and search tools needed for the specific checkout. Keep write, shell, and external connector permissions unavailable to the reviewers. [Claude Code workflow documentation](https://code.claude.com/docs/en/workflows)
3. Save the workflow's returned object in a local file outside the worktree. Run `pilot record "$RESULT_FILE" --reviewer "$REVIEWER_SESSION_ID"` with the actual independent reviewer session ID. A cancelled or incomplete result stays pending. The recorder validates the plan, head, assigned slices, and independent reviewer identity. Run `pilot status` to see the current verdict. The full reports are in the existing local review receipts.
4. Repeat `next` and `record` for the remaining lanes. Keep the scope at one lane per invocation until real workflow behavior, authentication, and usage are measured. Record wall time for each completed lane and use `scripts/claude-review/usage.py` on the local Claude transcripts for available token buckets.

The fixture path automates both sides of the handoff. The first live trial uses operator-controlled Claude launch and receipt import. A live Symphony hook needs a trusted worker-completion signal and finishing-gate proof. The upstream `after_run` hook fires on failure as well as success, so the fixture hook on its own is unsuitable for production use. Keep external PR creation and live backlog updates outside this pilot. A same-repository PR can trigger Baseball Theater's preview deployment.

To stop using the pilot, stop its process and use the existing manual review procedure. Its receipts share the planner's revision and policy key. The handoff files and fixture workspaces stay in the disposable pilot directory.

## Verification record

The reference runtime was built at the pinned revision with Elixir 1.19.5 and OTP 28. Symphony published the handoff for a successful fixture turn and published none for a failed turn. The published handoff then ran the saved Claude script with fixture responses in separate processes. The first run launched only the behavior lane, the second launched only the evidence lane, and the third launched zero lanes. Both receipts name the same pinned commit. These checks used zero inference calls. Claude Code 2.1.337 was installed in the test environment and reported no signed-in account. Live handback behavior and subscription usage still need a signed-in trial.
