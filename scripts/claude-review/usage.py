#!/usr/bin/env python3
"""Summarize numeric Claude Code usage from local JSONL without exporting transcript content."""

import argparse
from collections import defaultdict
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from review import USAGE_FIELDS


def summarize(files):
    # A Claude assistant message may appear on multiple JSONL lines for its content blocks.
    usage = {}
    reads = {}
    malformed = 0
    unidentified = 0
    for file in files:
        with file.open(encoding="utf-8") as lines:
            for line in lines:
                try:
                    row = json.loads(line)
                except ValueError:
                    malformed += 1
                    continue
                if not isinstance(row, dict) or row.get("type") != "assistant":
                    continue
                message = row.get("message")
                if not isinstance(message, dict):
                    continue
                message_id = message.get("id")
                model = message.get("model")
                if not isinstance(model, str) or not model:
                    unidentified += int(isinstance(message.get("usage"), dict))
                    continue
                blocks = message.get("content")
                for block in blocks if isinstance(blocks, list) else ():
                    if not isinstance(block, dict) or block.get("type") != "tool_use" or block.get("name") != "Read":
                        continue
                    payload = block.get("input")
                    path = payload.get("file_path") if isinstance(payload, dict) else None
                    tool_id = block.get("id")
                    if isinstance(path, str) and path and isinstance(tool_id, str) and tool_id:
                        reads[(model, tool_id)] = path
                if not isinstance(message.get("usage"), dict):
                    continue
                if not isinstance(message_id, str) or not message_id:
                    unidentified += 1
                    continue
                counts = usage.setdefault((model, message_id), {})
                for name in USAGE_FIELDS:
                    value = message["usage"].get(name)
                    if type(value) is int and value >= 0:
                        counts[name] = max(value, counts.get(name, 0))
    models = defaultdict(list)
    for (model, _), counts in usage.items():
        models[model].append(counts)
    total_reads = len(reads)
    distinct_files = len(set(reads.values()))
    return {
        "read_calls": total_reads, "distinct_read_files": distinct_files,
        "repeated_read_calls": total_reads - distinct_files,
        "invalid_json_lines": malformed, "unidentified_usage_rows": unidentified,
        "models": {
            model: {
                "messages": len(messages),
                "counters": {
                    field: {
                        "value": sum(observed) if observed else None, "messages_observed": len(observed),
                    }
                    for field in sorted(USAGE_FIELDS)
                    for observed in [[m[field] for m in messages if field in m]]
                },
            } for model, messages in sorted(models.items())
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("transcripts", type=Path, nargs="+")
    try:
        print(json.dumps(summarize(cli.parse_args().transcripts), indent=2))
    except (OSError, UnicodeError) as error:
        cli.exit(1, f"usage: {error}\n")
