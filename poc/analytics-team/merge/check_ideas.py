#!/usr/bin/env python3
"""Coverage check for the lead's synthesis (merge/SELECT.md).

Run from the worktree root:  python3 poc/analytics-team/merge/check_ideas.py

Checks, and exits non-zero if any fails:
1. The four card decks hold 393 distinct idea IDs.
2. Every one of those IDs appears exactly once in IDEAS.md (in a theme, in Meta or in Parked).
3. IDEAS.md names no ID that the decks do not hold.
4. IDEAS.md has 20 to 35 themes, a Meta section and a Parked section.
5. SHORTLIST.md has 24 candidates, every ID on a candidate's "from:" line exists,
   no ID is merged into two candidates, and every candidate has the seven required fields.
It reads only Markdown in poc/analytics-team; it opens no data.
"""
import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
ID = re.compile(r"\b(?:BOD|COG|ECO|FIN|GT|INF|MAC|NAR|NET|OSP|PHY|SIG|SPA|WRD)-\d\d\b")
ROW = re.compile(r"^\|\s*((?:BOD|COG|ECO|FIN|GT|INF|MAC|NAR|NET|OSP|PHY|SIG|SPA|WRD)-\d\d)\s*\|")
FIELDS = ["**Claim:**", "**Metric:**", "**Best alternative to beat:**", "**Primary test:**", "**Judge:**", "**Callout:**",
          "**Risks the adversary should hit hardest:**"]

problems = []

deck = Counter()
for group in "abcd":
    for line in (ROOT / "merge" / f"cards-{group}.md").read_text().splitlines():
        m = ROW.match(line)
        if m:
            deck[m.group(1)] += 1
if len(deck) != 393 or any(c != 1 for c in deck.values()):
    problems.append(f"decks hold {len(deck)} distinct IDs, {sum(deck.values())} rows (want 393 and 393)")

ideas_text = (ROOT / "IDEAS.md").read_text()
found = Counter(ID.findall(ideas_text))
missing = sorted(set(deck) - set(found))
repeated = sorted(i for i, c in found.items() if c != 1)
unknown = sorted(set(found) - set(deck))
if missing:
    problems.append(f"IDEAS.md is missing {len(missing)}: {missing}")
if repeated:
    problems.append(f"IDEAS.md names these more than once: {repeated}")
if unknown:
    problems.append(f"IDEAS.md names IDs not in the decks: {unknown}")
themes = len(re.findall(r"^## Theme \d+:", ideas_text, flags=re.M))
if not 20 <= themes <= 35:
    problems.append(f"IDEAS.md has {themes} themes (want 20 to 35)")
for heading in ("## Meta: the discovery machine", "## Parked"):
    if heading not in ideas_text:
        problems.append(f"IDEAS.md lacks the section '{heading}'")

short_text = (ROOT / "SHORTLIST.md").read_text()
heads = re.findall(r"^## (C\d\d): .*\(from: ([^)]*)\)\s*$", short_text, flags=re.M)
if len(heads) != 24:
    problems.append(f"SHORTLIST.md has {len(heads)} candidate headings (want 24)")
merged = Counter()
for cand, ids in heads:
    for i in ID.findall(ids):
        merged[i] += 1
        if i not in deck:
            problems.append(f"{cand} merges unknown ID {i}")
twice = sorted(i for i, c in merged.items() if c > 1)
if twice:
    problems.append(f"SHORTLIST.md merges these into two candidates: {twice}")
blocks = re.split(r"^## C\d\d: ", short_text, flags=re.M)[1:]
for (cand, _), block in zip(heads, blocks):
    for field in FIELDS:
        if field not in block:
            problems.append(f"{cand} lacks {field}")
for heading in ("## Why these 24", "## Strong ideas left out and why"):
    if heading not in short_text:
        problems.append(f"SHORTLIST.md lacks the section '{heading}'")

print(f"decks: {len(deck)} IDs; IDEAS.md: {len(found)} distinct IDs, {themes} themes; SHORTLIST.md: {len(heads)} candidates merging {len(merged)} IDs")
if problems:
    print("FAIL")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("OK: every ID appears exactly once in IDEAS.md, and the shortlist is well formed")
