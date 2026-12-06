#!/usr/bin/env python3
"""Pass a verified, pinned commit from Symphony to the existing independent review planner."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
import review

ROOT = Path(__file__).resolve().parents[2]


def pinned(repo, sha):
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha) or review.revision(repo, sha) != sha:
        raise ValueError("base and head must be full commit SHAs")
    return sha


def verification(repo, base, head, simulated):
    if simulated:
        if review.git(repo, "remote").strip():
            raise ValueError("fixture mode requires a disposable repository with no remotes")
        review.git(repo, "diff", "--check", "--no-ext-diff", "--no-textconv", base, head, "--")
        return {"mode": "fixture"}
    # The existing verifier's full stamp includes every non-ignored byte. Check exact equality.
    js = """
        import { readStamp, treeManifest, manifestHash } from './scripts/backlog-vault/verify-stamp.ts';
        const root = process.argv[1];
        const stamp = readStamp(root);
        if (stamp && stamp.hash === manifestHash(treeManifest(root))) {
            console.log(JSON.stringify({ mode: stamp.mode, hash: stamp.hash }));
        }
    """
    checked = subprocess.run(
        ["node", "--input-type=module", "-e", js, str(repo)], cwd=ROOT,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True, timeout=60,
    )
    if not checked.stdout.strip():
        raise ValueError("the pinned worktree needs a matching pnpm verify --all or --full stamp")
    return json.loads(checked.stdout)


def finish_gate(repo):
    env = os.environ.copy()
    env.pop("BT_VERIFY_ONLY", None)
    env["BT_VERIFY_SHADOW"] = "0"
    result = subprocess.run(["pnpm", "verify", "--all"], cwd=repo, env=env, stdout=sys.stderr, check=False)
    if result.returncode:
        raise ValueError(f"finishing verification exited {result.returncode}")


def prepare(repo, base, head, task, destination, simulated):
    base, head = pinned(repo, base), pinned(repo, head)
    review.clean(repo, {"head": head})
    inputs = {"base": base, "head": head, "task": task, "task_hash": hashlib.sha256(task.encode()).hexdigest()}
    if destination.exists():
        saved = json.loads(destination.read_text())
        if any(saved.get(key) != value for key, value in inputs.items()):
            raise ValueError("handoff already exists with different inputs")
    elif not simulated:
        # Bind the finishing gate to this commit rather than accepting a pre-existing tree stamp.
        finish_gate(repo)
        review.clean(repo, {"head": head})
    proof = verification(repo, base, head, simulated)
    review.clean(repo, {"head": head})
    packet = inputs | {"verification": proof}
    try:
        with tempfile.NamedTemporaryFile("w", dir=destination.parent) as file:
            json.dump(packet, file)
            file.flush()
            try:
                # Linking a complete, private file makes duplicate handoffs harmless.
                destination.hardlink_to(file.name)
            except FileExistsError:
                if json.loads(destination.read_text()) != packet:
                    raise ValueError("handoff already exists with different inputs") from None
    except FileNotFoundError:
        raise ValueError("create the handoff directory first") from None
    return {"head": head, "mode": proof["mode"]}


def read_handoff(repo, file, task_path):
    packet = json.loads(file.read_text())
    if not isinstance(packet, dict) or not isinstance(packet.get("task"), str) or not isinstance(packet.get("verification"), dict):
        raise ValueError("invalid pinned handoff")
    if hashlib.sha256(packet["task"].encode()).hexdigest() != packet.get("task_hash"):
        raise ValueError("the pinned task brief changed")
    base, head = pinned(repo, packet["base"]), pinned(repo, packet["head"])
    task_path.write_bytes(packet["task"].encode())
    data = review.plan(repo, base, head, context=task_path)
    review.clean(repo, data)
    proof = verification(repo, base, head, packet["verification"]["mode"] == "fixture")
    if proof != packet["verification"]:
        raise ValueError("the handoff verification no longer matches the pinned snapshot")
    return data, packet


def summary(repo, data, launched=()):
    state = review.review_state(repo, data)
    return {key: state[key] for key in ("id", "base", "head", "risk", "state", "pending")} | {
        "recorded": list(state["reports"]), "launched": list(launched),
    }


def lane_input(repo, data, packet, slot):
    lane = review.brief(data, slot)
    job = lane["job"]
    role = "db-reviewer" if slot == "database" else "pre-pr-reviewer"
    diff_args = ["diff", "--no-ext-diff", "--no-textconv", data["base"], data["head"], "--"]
    if slot == "database" and not data["forced_database"]:
        diff_args += [item["path"] for item in lane["files"]]
    diff = review.git(repo, *diff_args)
    return {
        "plan": data["id"], "slot": slot, "model": job["model"], "effort": job["effort"],
        "slices": job["slices"], "brief": lane, "task": packet["task"], "diff": diff.decode(errors="replace"),
        "review_rules": (ROOT / ".claude/agents" / (role + ".md")).read_text(),
        "worktree": str(repo),

    }


def persist(repo, data, envelope, reviewer):
    if not isinstance(envelope, dict):
        raise ValueError("invalid workflow handback")
    report = envelope.get("review")
    if not isinstance(report, dict) or report.get("complete") is not True:
        raise ValueError("the reviewer did not attest a complete lane")
    review.clean(repo, data)
    review.save(repo, data, envelope["slot"], {
        "plan": envelope["plan"], "slot": envelope["slot"], "reviewer": reviewer,
        "covered": report["covered"], "findings": report["findings"],
    })


def fixture_review(request, directory):
    fixture = json.loads((directory / (request["slot"] + ".json")).read_text())
    # Execute the saved workflow's script body with a fixture for the one documented agent() call.
    command = ["node", str(ROOT / "scripts/claude-review/symphony/mock-workflow.js")]
    payload = json.dumps({"args": request, "result": fixture["review"]})
    result = subprocess.run(command, input=payload, capture_output=True, text=True, check=True, timeout=15)
    return json.loads(result.stdout), fixture["reviewer"]


def run(repo, handoff, fixtures, max_lanes):
    started = time.monotonic_ns()
    with tempfile.TemporaryDirectory(prefix="bt-review-pilot-") as temp:
        task_path = Path(temp) / "task"
        data, packet = read_handoff(repo, handoff, task_path)
        if packet["verification"]["mode"] != "fixture":
            raise ValueError("automated pilot dispatch requires a disposable fixture; use next and record for Claude")
        folder = review.receipts_dir(repo, data)
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (folder / "dispatch.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("a pilot runner is already active for this handoff") from None
            pending = review.review_state(repo, data)["pending"][:max_lanes]
            launched = []
            for name in pending:
                result, reviewer = fixture_review(lane_input(repo, data, packet, name), fixtures)
                persist(repo, data, result, reviewer)
                launched.append(name)
            return summary(repo, data, launched) | {"elapsed_ms": (time.monotonic_ns() - started) // 1_000_000}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--handoff", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("prepare", help="publish the pinned, independently checked snapshot")
    capture.add_argument("--base", required=True)
    capture.add_argument("--head", required=True)
    capture.add_argument("--task", type=Path, required=True)
    capture.add_argument("--fixture-check", action="store_true")
    commands.add_parser("status", help="show the pinned snapshot and review state")
    commands.add_parser("next", help="print arguments for the next Claude workflow lane")
    record = commands.add_parser("record", help="validate and persist one Claude handback")
    record.add_argument("report", type=Path)
    record.add_argument("--reviewer", required=True, help="actual independent Claude reviewer session ID")
    launch = commands.add_parser("run", help="run disposable fixture lanes without model calls")
    launch.add_argument("--fixtures", type=Path, required=True)
    launch.add_argument("--max-lanes", type=int, default=1)
    opts = parser.parse_args()
    repo = opts.repo.resolve()
    try:
        if opts.command == "prepare":
            result = prepare(repo, opts.base, opts.head, opts.task.read_bytes().decode(), opts.handoff, opts.fixture_check)
        elif opts.command == "run":
            if opts.max_lanes < 1:
                raise ValueError("--max-lanes must be positive")
            result = run(repo, opts.handoff, opts.fixtures, opts.max_lanes)
        else:
            with tempfile.TemporaryDirectory(prefix="bt-review-pilot-") as temp:
                data, packet = read_handoff(repo, opts.handoff, Path(temp) / "task")
                result = summary(repo, data)
                if opts.command == "next" and result["pending"]:
                    result["workflow_args"] = lane_input(repo, data, packet, result["pending"][0])
                if opts.command == "record":
                    report = json.loads(opts.report.read_text())
                    if packet["verification"]["mode"] == "fixture":
                        raise ValueError("use run --fixtures for fixture receipts")
                    persist(repo, data, report, opts.reviewer)
                    result = summary(repo, data)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"pilot: {exc}\n")
    except KeyboardInterrupt:
        parser.exit(130, "pilot: interrupted; recorded lanes are retained\n")


if __name__ == "__main__":
    main()
