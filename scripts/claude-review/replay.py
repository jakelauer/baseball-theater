#!/usr/bin/env python3
"""Compare committed-diff review dispatch on first-parent merges without starting agents."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from review import changed_files, classify, database_paths, git, paths, revision, tracker_relevance


def legacy_count(files, db):
    names = [file["path"] for file in files]
    if not names or all(path.startswith("changelog.d/") for path in names):
        return 0
    wide = sum(file["lines"] or 0 for file in files) >= 100 or any(paths.is_sensitive(path) for path in names)
    return (4 if wide else 1) + bool(db)


def replay(repo, tip, limit):
    ref = revision(repo, tip)
    merges = git(repo, "rev-list", "--first-parent", "--merges", "-n", str(limit), ref).decode().split()
    counts = Counter()
    risks = Counter()
    for head in merges:
        base = revision(repo, head + "^1")
        files = changed_files(repo, base, head)
        names = [file["path"] for file in files]
        db = database_paths(repo, base, head, names)
        risk, _, jobs = classify(files, db)
        risks[risk] += 1
        counts["baseline_assignments"] += legacy_count(files, db)
        counts["proposed_assignments"] += len(jobs)
        counts["database_specialists"] += bool(db)
        counts["tracker_deferral_candidates"] += tracker_relevance(names) == "defer"
    return {"tip": ref, "requested": limit, "merges": len(merges), "proposed_tiers": dict(risks), **counts}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("tip")
    cli.add_argument("--repo", type=Path, default=Path.cwd())
    cli.add_argument("--limit", type=int, default=60)
    args = cli.parse_args()
    if args.limit < 1:
        cli.error("--limit must be positive")
    try:
        print(json.dumps(replay(args.repo, args.tip, args.limit), indent=2))
    except (ValueError, OSError) as error:
        cli.exit(1, f"replay: {error}\n")
