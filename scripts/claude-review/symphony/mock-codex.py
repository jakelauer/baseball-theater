#!/usr/bin/env python3
"""Produce a disposable commit using the Codex app-server events Symphony expects."""

import json
import os
from pathlib import Path
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def commit_fixture():
    git("init", "-q", "--initial-branch=fixture")
    git("config", "user.name", "Review Pilot")
    git("config", "user.email", "review-pilot@example.test")
    git("commit", "-q", "--allow-empty", "-m", "Fixture base")
    file = Path("example.ts")
    file.write_text("".join(f"export const value{i} = {i};\n" for i in range(120)))
    git("add", str(file))
    git("commit", "-q", "-m", "Fixture change")
    (Path(os.environ["BT_PILOT_DIR"]) / "completed-head").write_text(git("rev-parse", "HEAD"))


def send(**message):
    print(json.dumps(message), flush=True)


for line in sys.stdin:
    event = json.loads(line)
    match event.get("method"):
        case "initialize":
            send(id=event["id"], result={})
        case "thread/start":
            send(id=event["id"], result={"thread": {"id": "fixture-thread"}})
        case "turn/start":
            send(id=event["id"], result={"turn": {"id": "fixture-turn"}})
            if os.environ.get("BT_PILOT_WORKER_FAIL") == "1":
                send(method="turn/failed", params={"turn": {"id": "fixture-turn", "status": "failed"}})
            else:
                commit_fixture()
                send(method="turn/completed", params={"turn": {"id": "fixture-turn", "status": "completed"}})
