#!/usr/bin/env python3
"""Plan independent review from committed Git objects and resume from local receipts."""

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

from importlib import import_module

sys.dont_write_bytecode = True
paths = import_module("plan-review")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
LOOP = ROOT / "docs/v3/LOOP.md"
SLICES = {
    "correctness": (1, 2, 3, 4, 5, 12, 13, 15, 21, 22, 23, 25, 31, 38),
    "contracts": (6, 7, 8, 14, 16, 20, 24, 29, 32),
    "tests": (12, 31, 33, 38, 42),
    "docs": (9, 10, 11, 17, 18, 19, 26, 27, 28, 30, 34, 35, 36, 37, 39, 40, 41),
}
FOCUS = {
    "correctness": "Trace changed behavior, error paths and invariants.",
    "contracts": "Trace changed interfaces through every affected caller, adapter and test double.",
    "tests": "Find missing coverage and checks that would pass on broken code.",
    "docs": "Check semantic changes against comments, source requirements, docs and records.",
    "database": "Apply the db-reviewer specialist procedure to the database changes.",
}


def git(repo, *args, ok=(0,)):
    result = subprocess.run(
        ["git", "--no-optional-locks", "--literal-pathspecs", "-C", str(repo), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if result.returncode not in ok:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "git " + args[0] + " failed")
    return result.stdout


def revision(repo, ref):
    return git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


def changed_files(repo, base, head):
    # Represent a rename as deletion plus addition. Both path classes matter, including for copies.
    raw = git(repo, "diff", "--numstat", "-z", "--no-renames", "--no-ext-diff", "--no-textconv", base, head, "--")
    files = []
    for line in raw.split(b"\0")[:-1]:
        add, delete, path = line.split(b"\t", 2)
        lines = None if add == b"-" or delete == b"-" else int(add) + int(delete)
        files.append({"path": os.fsdecode(path), "lines": lines})
    return files


def database_paths(repo, base, head, names):
    found = {p for p in names if p.startswith("functions/src/adapters/postgres/") or p.endswith(".sql")}
    found.update(p for p in names if p in {
        "functions/src/services/data-classification.ts", "functions/src/services/personal-data.ts",
    })
    candidates = [p for p in names if p.startswith("functions/src/")]
    pattern = r"drizzle-orm|sql`|\.execute\("
    for tree in (base, head) if candidates else ():
        matches = git(repo, "grep", "-I", "-l", "-z", "-E", pattern, tree, "--", *candidates, ok=(0, 1))
        found.update(os.fsdecode(match.split(b":", 1)[1]) for match in matches.split(b"\0") if match)
    return sorted(found)


def slot(name, slices, model):
    return {"id": name, "slices": list(slices), "model": model, "effort": "high" if model == "opus" else "medium"}


def classify(files, db, full=False, elevate=False):
    names = [f["path"] for f in files]
    lines = sum(f["lines"] or 0 for f in files)
    sensitive = elevate or any(paths.is_sensitive(p) for p in names)
    wide = lines >= 100 or len(names) >= 10 or any(f["lines"] is None for f in files)
    wide |= any(paths.is_reviewer_path(p) or p.startswith(".claude/") for p in names)
    if not names or (not sensitive and all(re.fullmatch(r"changelog\.d/[SB][0-9]+\.md", p) for p in names)):
        risk, jobs = "none", []
    elif sensitive or (wide and full):
        risk = "sensitive" if sensitive else "wide"
        jobs = [slot(name, [name], "opus" if sensitive else "sonnet") for name in SLICES]
    elif wide:
        risk, jobs = "wide", [
            slot("behavior", ["correctness", "contracts"], "sonnet"),
            slot("evidence", ["tests", "docs"], "sonnet"),
        ]
    else:
        risk, jobs = "routine", [slot("general", SLICES, "sonnet")]
    for job in jobs:
        job["read_full"] = sensitive or full
    if db:
        jobs.append(slot("database", ["database"], "opus"))
    return risk, lines, jobs


def checklist():
    block = LOOP.read_text().split("### Review-class checklist\n", 1)[1].split("\n## ", 1)[0]
    items = dict((int(n), line) for n, line in re.findall(r"^(\d+)\. (.+)$", block, re.MULTILINE))
    expected = {i for ids in SLICES.values() for i in ids}
    if set(items) != expected:
        raise ValueError("review checklist and assignments disagree")
    return items


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def plan(repo, base_ref, head_ref, full=False, elevate=False, force_db=False, context=None):
    target, head = revision(repo, base_ref), revision(repo, head_ref)
    bases = git(repo, "merge-base", "--all", target, head).decode().split()
    if len(bases) != 1:
        raise ValueError("review requires a unique merge base")
    base = bases[0]
    files = changed_files(repo, base, head)
    db = database_paths(repo, base, head, [f["path"] for f in files])
    risk, lines, jobs = classify(files, db or force_db, full, elevate)
    items = checklist()
    policy = [HERE / "review.py", HERE / "plan-review.py", LOOP, ROOT / "CLAUDE.md", ROOT / "docs/engineering/review-operation.md"]
    policy.extend(ROOT / ".claude/agents" / f"{agent}.md" for agent in ("pre-pr-reviewer", "db-reviewer"))
    workflow = ROOT / ".claude/workflows/bt-review-lane.js"
    if workflow.exists():
        policy.append(workflow)
    data = {
        "base": base, "head": head, "risk": risk, "changed_lines": lines, "files": files,
        "task_context": hashlib.sha256(context.read_bytes()).hexdigest() if context else None,
        "database_paths": db, "jobs": jobs, "full": full, "elevated": elevate, "forced_database": force_db,
        "policy": fingerprint([hashlib.sha256(p.read_bytes()).hexdigest() for p in policy]),
    }
    data["id"] = fingerprint(data)
    for job in jobs:
        job["focus"] = {name: FOCUS[name] for name in job["slices"]}
        job["checklist"] = {i: items[i] for name in job["slices"] for i in SLICES.get(name, ())}
    return data


def clean(repo, data):
    if revision(repo, "HEAD") != data["head"] or git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all"):
        raise ValueError("review receipts require the committed head in a clean item worktree")


USAGE_FIELDS = {
    "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens",
    "output_tokens", "reasoning_tokens",
}


def validate_report(report, data, name):
    if not isinstance(report, dict) or not set(report) <= {"plan", "slot", "reviewer", "covered", "findings", "usage", "duration_ms", "model", "effort"}:
        raise ValueError("invalid report fields")
    job = next((j for j in data["jobs"] if j["id"] == name), None)
    if not job or report.get("plan") != data["id"] or report.get("slot") != name:
        raise ValueError("report does not match the current plan and slot")
    if sorted(job["slices"]) != sorted(report.get("covered", [])):
        raise ValueError("report must attest every assigned slice")
    if not isinstance(report.get("reviewer"), str) or not report["reviewer"].strip():
        raise ValueError("reviewer must identify the independent review session")
    for field in ("model", "effort"):
        if field in report and (not isinstance(report[field], str) or not report[field].strip()):
            raise ValueError(f"{field} must be a nonempty string")
    findings = report.get("findings")
    if not isinstance(findings, list) or any(
        not isinstance(f, dict) or set(f) != {"severity", "evidence"}
        or f["severity"] not in ("real", "nit", "later")
        or not isinstance(f["evidence"], str) or not f["evidence"].strip()
        for f in findings
    ):
        raise ValueError("findings must list severity and nonempty evidence")
    usage = report.get("usage", {})
    if not isinstance(usage, dict) or not set(usage) <= USAGE_FIELDS or any(type(n) is not int or n < 0 for n in usage.values()):
        raise ValueError("usage must contain recognized nonnegative integer counters")
    if "duration_ms" in report and (type(report["duration_ms"]) is not int or report["duration_ms"] < 0):
        raise ValueError("duration_ms must be a nonnegative integer")


def receipts_dir(repo, data):
    common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().rstrip("\n")
    return Path(common) / "bt-review" / data["id"]


def receipts(repo, data):
    reports = {}
    folder = receipts_dir(repo, data)
    for job in data["jobs"]:
        path = folder / (job["id"] + ".json")
        if path.exists():
            record = json.loads(path.read_text())
            validate_report(record["report"], data, job["id"])
            reports[job["id"]] = record["report"]
    return reports


def save(repo, data, name, report):
    validate_report(report, data, name)
    folder = receipts_dir(repo, data)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / "write.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        existing = receipts(repo, data)
        if name in existing:
            if existing[name] != report:
                raise ValueError("a different report already exists for this slot")
            return
        if any(receipt["reviewer"] == report["reviewer"] for receipt in existing.values()):
            raise ValueError("each review slot requires a different independent reviewer")
        with tempfile.NamedTemporaryFile("w", dir=folder) as temp:
            json.dump({"recorded_at": int(time.time()), "report": report}, temp)
            temp.flush()
            os.fsync(temp.fileno())
            os.link(temp.name, folder / (name + ".json"))


def review_state(repo, data):
    reports = receipts(repo, data)
    pending = [j["id"] for j in data["jobs"] if j["id"] not in reports]
    blocking = any(f["severity"] == "real" for r in reports.values() for f in r["findings"])
    return {
        **data, "pending": pending, "reports": reports,
        "state": "changes-requested" if blocking else "pending" if pending else "complete",
    }


def brief(data, name):
    job = next((j for j in data["jobs"] if j["id"] == name), None)
    if job is None:
        raise ValueError("unknown slot")
    return {
        "plan": data["id"], "base": data["base"], "head": data["head"], "job": job,
        "files": data["files"] if name != "database" or data["forced_database"] else [
            f for f in data["files"] if f["path"] in data["database_paths"]
        ],
    }


def callers(repo, head_ref, path, limit):
    # Match the literal module stem in committed source as a starting point for semantic inspection.
    # Dynamic imports, aliased names, reexports and generic names require manual follow-up.
    head = revision(repo, head_ref)
    stem = Path(path).stem
    if len(stem) < 3 or stem in ("index", "types"):
        return {"hints": [], "total": None, "reason": "module name requires symbol-aware search"}
    names = git(repo, "grep", "-I", "-l", "-z", "-F", "-e", stem, head, "--", "web/src", "functions/src", "packages", "e2e", ok=(0, 1))
    hints = [os.fsdecode(name.split(b":", 1)[1]) for name in names.split(b"\0") if name]
    hints = [p for p in hints if p != path and p.endswith((".ts", ".tsx", ".js", ".mjs"))]
    return {"hints": hints[:limit], "total": len(hints)}


def tracker_relevance(files):
    # Keep unknown paths and mixed changes in the assessment lane.
    worker_roles = {
        f".claude/agents/{role}.md" for role in
        ("story-worker", "design-worker", "bug-worker", "fix-worker", "pre-pr-reviewer", "fix-plan-reviewer")
    }
    procedural = (".claude/skills/run-backlog/", "docs/engineering/", "scripts/claude-review/", "changelog.d/")
    return "defer" if all(p in worker_roles or p.startswith(procedural) for p in files) else "assess"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repo", type=Path, default=Path.cwd(), help="item worktree or Git checkout")
    cli.add_argument("--full", action="store_true", help="use four independent lanes on wide changes")
    cli.add_argument("--elevate", action="store_true", help="override scope to sensitive")
    cli.add_argument("--database", action="store_true", help="add the database specialist")
    cli.add_argument("--context", type=Path, help="acceptance criteria or review brief, used only as an evidence key")
    commands = cli.add_subparsers(dest="command", required=True)
    snapshot = commands.add_parser("plan")
    snapshot.add_argument("base")
    snapshot.add_argument("head", nargs="?", default="HEAD")
    commands.add_parser("next").add_argument("base")
    lane = commands.add_parser("brief")
    lane.add_argument("base")
    lane.add_argument("slot")
    hints = commands.add_parser("callers")
    hints.add_argument("head")
    hints.add_argument("path")
    tracker = commands.add_parser("tracker", help="classify a landed product diff for review-tracker relevance")
    tracker.add_argument("base")
    tracker.add_argument("head")
    record = commands.add_parser("record")
    record.add_argument("base")
    record.add_argument("slot")
    record.add_argument("report", type=Path)
    args = cli.parse_args()
    try:
        if args.command == "callers":
            print(json.dumps(callers(args.repo, args.head, args.path, 20), indent=2))
            return
        if args.command == "tracker":
            files = changed_files(args.repo, revision(args.repo, args.base), revision(args.repo, args.head))
            print(tracker_relevance([f["path"] for f in files]))
            return
        data = plan(args.repo, args.base, getattr(args, "head", "HEAD"), args.full, args.elevate, args.database, args.context)
        if args.command != "plan":
            clean(args.repo, data)
        if args.command == "record":
            save(args.repo, data, args.slot, json.loads(args.report.read_text()))
            print(data["id"])
        else:
            result = data
            if args.command == "next":
                result = review_state(args.repo, data)
                result = {key: result[key] for key in ("id", "base", "head", "risk", "pending", "state", "reports")} | {
                    "jobs": [{key: job[key] for key in ("id", "slices", "model", "effort")} for job in data["jobs"]],
                }
            elif args.command == "brief":
                result = brief(data, args.slot)
            print(json.dumps(result, indent=2))
    except (ValueError, OSError, KeyError, TypeError, IndexError) as error:
        cli.exit(1, f"review: {error}\n")


if __name__ == "__main__":
    main()
