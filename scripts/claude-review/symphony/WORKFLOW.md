---
tracker:
    kind: memory
    active_states: [Todo]
    terminal_states: [Done]
polling:
    interval_ms: 1000
workspace:
    root: $BT_PILOT_WORKSPACES
hooks:
    timeout_ms: 15000
    after_run: |
        if ! test -s "$BT_PILOT_DIR/completed-head"; then
          touch "$BT_PILOT_DIR/hook-without-completion"
          exit 0
        fi
        head="$(cat "$BT_PILOT_DIR/completed-head")"
        test "$head" = "$(git rev-parse HEAD)" || exit 1
        exec python3 "$BT_PILOT_TOOLS/pilot.py" --repo "$PWD" --handoff "$BT_PILOT_DIR/handoff.json" prepare           --base "$(git rev-parse HEAD^)" --head "$head" --task "$BT_PILOT_DIR/task.md" --fixture-check
agent:
    max_concurrent_agents: 1
    max_turns: 1
codex:
    command: 'python3 "$BT_PILOT_TOOLS/symphony/mock-codex.py"'
    approval_policy: never
    thread_sandbox: workspace-write
    turn_timeout_ms: 20000
observability:
    dashboard_enabled: false
---

Produce the disposable fixture commit for {{ issue.identifier }}. The app-server in this configuration is a local fixture.
