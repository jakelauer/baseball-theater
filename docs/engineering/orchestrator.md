# Baseball Theater disposable orchestrator

The controller takes a bounded batch from admission to a guarded local landing. It uses the existing admission rules, worktree helper, review planner, and revision-bound receipts. The disposable adapter uses real Git and executable Node acceptance tests, with fixture implementers and simulated PR and CI state. Subscription profiles can launch Claude directly for a review-only trial or for one full disposable item.

## Start and control a run

Requires Node 24, Python 3, Bash, and Git. Run from the product checkout.

```sh
run_dir="$(mktemp -d)"
controller() {
  node scripts/backlog-vault/orchestrator/cli.ts "$@"
}
controller init --dir "$run_dir"
controller start --dir "$run_dir" --limit 1 --events
```

The first fixture item receives a blocking independent review finding. The controller fixes it, verifies the new head, collects new review receipts, opens a simulated PR, runs the fixture CI check, and lands the exact head on `pilot-target`. All objects, receipts, events, and worktrees live under the disposable directory. The controller refuses repositories with remotes. Each directory holds one persistent run.

Use `--limit 5 --parallel 2` on a new directory to see concurrent item preparation. S3 parks for an owner decision, S4 waits for its dependency on S3, and unrelated S5 still advances. The fixture holds dependencies until landed. If another item moves the target, the controller integrates that revision and gets verification and review for the resulting new head.

| Command                                       | What it does                                                                                                                                             |
| --------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `controller status --dir "$run_dir" --events` | Shows each phase, exact commit, park reason, and event history.                                                                                          |
| `controller pause --dir "$run_dir"`           | Stops new work. In-flight operations may finish and save evidence.                                                                                       |
| `controller stop --dir "$run_dir"`            | Stops dispatch and cancels interruptible work. Ctrl+C has the same effect. A synchronous Git or fixture check may finish before the signal is processed. |
| `controller resume --dir "$run_dir" --events` | Acquires the local runner lock, reconciles commits and receipts, and continues unfinished work.                                                          |

For a manual interruption demo, start a new run with `--delay 5000`. Stop it during the fixture worker from another terminal, then resume. The integration tests also kill the controller after a review receipt, after simulated PR creation, and just after the Git ref update that lands the item. Those tests inspect the persisted evidence after restart.

In a pair of five-item fixture runs with a 300 ms simulated worker delay, three items landed after one fix each. One item parked and its dependent remained unclaimed. The serial run took 8.7 seconds and collected 12 fixture review receipts. The two-slot run took 8.3 seconds and collected 14 receipts because an intervening landing advanced the target. Both runs made zero model calls. Keep the first provider trial serial. Before expanding provider concurrency, measure the time saved by overlapping implementation against the inference cost of re-reviewing an updated head.

## Single Claude trial

Both Claude profiles are limited to one disposable item and one active slot. The `claude` profile runs implementation and independent review. Use `claude-review` to keep the fixture implementer and exercise only the provider-backed reviews. Use the official Claude CLI and confirm that external metered usage is disabled for your account. The controller checks recognizable subscription authentication before each inference call and refuses common API and provider overrides. [Claude Code authentication](https://code.claude.com/docs/en/authentication)

```sh
controller doctor --claude /path/to/claude
trial_dir="$(mktemp -d)"
controller init --dir "$trial_dir"
controller start --dir "$trial_dir" --profile claude \
  --claude /path/to/claude --confirm-subscription --events
```

Each invocation uses the read-only tool set and a structured response. The worker proposes the replacement for one fixture file, and the controller permits only the expected literal module grammar before it writes and commits the file. It runs fresh reviewer sessions on the planner's assignments. Review receipts carry the session ID and exposed usage. Worker results and review durations are tracked in the event log. Resume with the same `--claude` and `--confirm-subscription` flags. The profile is bound to the run. The full profile passes real findings back to the worker for up to two fix rounds. In the review-only profile, real findings park the item. An interrupted live call with an uncertain result also parks it to avoid a duplicate charge.

## Scope and rollout

Milestones 1 and 2 of the controller plan run without model credentials. The Claude adapter has a verified invocation and receipt contract against a local stub. Its first authenticated call, runtime output, quota behavior, and real review results need a subscription-backed trial. The product verification gate and real GitHub CI and merge queue are separate integration steps before live backlog adoption. Implementation against the actual product tree, cross-machine recovery, provider usage comparisons, and live repository mutations require their own acceptance checks.

For the first signed-in trial, retain the event log and compare `worker-usage` and `review-usage` with the session transcript. These events include the requested model and effort, the provider-reported model when available, the exposed token buckets, and duration. Successful provider responses are counted before their proposals or receipts pass local validation. Count launches, fixes, elapsed time, and interventions even if the item parks. Missing token fields and interrupted calls are unknown consumption. Subscription allowance and separately reported API prices are different measures. After a successful fixture trial, use fixed product diffs to compare decisions under both review routes before giving a worker or controller any product write authority. [Usage collection](review-operation.md)

To roll back, stop the disposable runner and use the manual review commands. The existing product workflow continues to own live claims, verification, and merging. [Review operations](review-operation.md)
