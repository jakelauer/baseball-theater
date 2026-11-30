#!/usr/bin/env bash
# Launch one headless lab agent. Usage: lab/spawn.sh <name> <model> <assignment-file>
# The agent works in poc/value-discovery/agents/<name>/ and logs its final reply to agents/<name>/agent.log
set -euo pipefail
ROOT=/home/user/baseball-theater/.claude/worktrees/poc-value-discovery
name=$1; model=$2; assign=$3
dir=$ROOT/poc/value-discovery/agents/$name
mkdir -p "$dir/scratch"
cp "$assign" "$dir/ASSIGNMENT.md"
cd "$ROOT"
prompt="You are lab agent '$name'. Your write area is poc/value-discovery/agents/$name/ . First read poc/value-discovery/lab/COMMON.md in full, then read your assignment at poc/value-discovery/agents/$name/ASSIGNMENT.md and carry it out completely, autonomously, without asking questions. Finish by writing RESULT.md as COMMON.md specifies."
nice -n 19 ionice -c3 timeout "${AGENT_TIMEOUT:-6600}" claude -p "$prompt" --model "$model" --permission-mode auto > "$dir/agent.log" 2>&1 || echo "EXIT $?" >> "$dir/agent.log"
