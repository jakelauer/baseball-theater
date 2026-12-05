"""Exercise routing and receipts against real Git history."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import review
import usage


class ReviewTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "--initial-branch=topic")
        self.git("config", "user.name", "Review Test")
        self.git("config", "user.email", "review@example.test")
        self.git("config", "commit.gpgsign", "false")
        self.file("functions/src/example.ts", "import { sql } from 'drizzle-orm';\n")
        self.file("web/src/session/auth.ts", "export const token = 1;\n")
        self.commit()
        self.base = review.revision(self.root, "HEAD")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], stderr=subprocess.PIPE)

    def file(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-m", "fixture")

    def plan(self, **kwargs):
        return review.plan(self.root, self.base, "HEAD", **kwargs)

    def report(self, data, name, findings=()):
        job = next(j for j in data["jobs"] if j["id"] == name)
        return {"plan": data["id"], "slot": name, "reviewer": f"session-{name}", "covered": job["slices"], "findings": list(findings)}

    def test_sensitive_rename_and_removed_sql_still_trigger(self):
        self.git("mv", "web/src/session/auth.ts", "web/src/elsewhere.ts")
        self.file("functions/src/example.ts", "export const query = 1;\n")
        self.commit()
        data = self.plan()
        self.assertEqual(data["risk"], "sensitive")
        self.assertEqual(data["database_paths"], ["functions/src/example.ts"])
        self.assertEqual(len(data["jobs"]), 5)
        self.assertEqual({k for j in data["jobs"] for k in j["checklist"]}, set(range(1, 43)))

    def test_binary_and_unusual_filename_route_without_truncation(self):
        name = "web/src/with\ttab\nand newline.bin"
        (self.root / name).write_bytes(b"\x00\x01")
        self.commit()
        data = self.plan()
        self.assertEqual(data["files"], [{"path": name, "lines": None}])
        self.assertEqual([j["id"] for j in data["jobs"]], ["behavior", "evidence"])
        full_jobs = self.plan(full=True)["jobs"]
        self.assertEqual(len(full_jobs), 4)
        self.assertTrue(all(job["read_full"] for job in full_jobs))

    def test_receipts_resume_and_never_apply_to_a_new_head_or_context(self):
        self.file("README.md", "info")
        self.commit()
        first = self.plan()
        self.assertEqual(review.review_state(self.root, first)["pending"], ["general"])
        report = self.report(first, "general")
        review.save(self.root, first, "general", report)
        review.save(self.root, first, "general", report)
        self.assertEqual(review.review_state(self.root, first)["state"], "complete")
        with self.assertRaisesRegex(ValueError, "different report"):
            review.save(self.root, first, "general", {**report, "duration_ms": 5})
        with tempfile.NamedTemporaryFile() as brief:
            brief.write(b"Updated acceptance criteria")
            brief.flush()
            self.assertEqual(review.review_state(self.root, self.plan(context=Path(brief.name)))["state"], "pending")
        self.file("README.md", "new")
        with self.assertRaisesRegex(ValueError, "clean item worktree"):
            review.clean(self.root, first)
        self.commit()
        second = self.plan()
        self.assertNotEqual(second["id"], first["id"])
        self.assertEqual(review.review_state(self.root, second)["state"], "pending")
        with self.assertRaisesRegex(ValueError, "current plan"):
            review.save(self.root, second, "general", report)

    def test_all_slots_must_finish_and_real_findings_block(self):
        self.file("README.md", "\n".join(str(n) for n in range(120)))
        self.commit()
        data = self.plan()
        report = self.report(data, "behavior")
        with self.assertRaisesRegex(ValueError, "every assigned slice"):
            review.save(self.root, data, "behavior", {**report, "covered": []})
        review.save(self.root, data, "behavior", report)
        self.assertEqual(review.review_state(self.root, data)["pending"], ["evidence"])
        finding = {"severity": "real", "evidence": "README:1 wrong result"}
        review.save(self.root, data, "evidence", self.report(data, "evidence", [finding]))
        self.assertEqual(review.review_state(self.root, data)["state"], "changes-requested")

    def test_empty_and_changelog_fragment_diff_need_no_agents(self):
        self.assertEqual(self.plan()["jobs"], [])
        self.file("changelog.d/S42.md", "Add a feature")
        self.commit()
        self.assertEqual(self.plan()["jobs"], [])
        self.file("changelog.d/README.md", "Rules")
        self.commit()
        self.assertEqual(len(self.plan()["jobs"]), 1)

    def test_review_lanes_require_distinct_sessions(self):
        self.file("README.md", "\n".join(str(n) for n in range(120)))
        self.commit()
        data = self.plan()
        report = self.report(data, "behavior")
        review.save(self.root, data, "behavior", report)
        with self.assertRaisesRegex(ValueError, "different independent reviewer"):
            review.save(self.root, data, "evidence", {**self.report(data, "evidence"), "reviewer": report["reviewer"]})

    def test_tracker_deferral_is_limited_to_procedural_scope(self):
        runner = ".claude/skills/run-backlog/SKILL.md"
        self.assertEqual(review.tracker_relevance([runner, "docs/engineering/agent-efficiency.md"]), "defer")
        self.assertEqual(review.tracker_relevance([runner, "web/src/routes.tsx"]), "assess")
        self.assertEqual(review.tracker_relevance([".claude/skills/backlog-review/start.md"]), "assess")

    def test_automatically_loaded_instructions_stay_small(self):
        for name in ("CLAUDE.md", ".claude/skills/run-backlog/SKILL.md", ".claude/skills/backlog-review/SKILL.md"):
            self.assertLess((review.ROOT / name).stat().st_size, 8192, name)

    def test_explicit_stacked_base(self):
        self.file("web/src/session/auth.ts", "parent stack changes auth")
        self.commit()
        parent = review.revision(self.root, "HEAD")
        self.file("README.md", "child")
        self.commit()
        data = review.plan(self.root, parent, "HEAD")
        self.assertEqual(data["base"], parent)
        self.assertEqual(data["risk"], "routine")


class UsageTest(unittest.TestCase):
    def test_usage_preserves_unknown_buckets_and_deduplicates_content_blocks(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "session.jsonl"
            rows = [
                {"type": "assistant", "message": {"id": "a", "model": "sonnet", "usage": {"output_tokens": 2, "cache_read_input_tokens": 80}}},
                {"type": "assistant", "message": {"id": "a", "model": "sonnet", "usage": {"output_tokens": 7}}},
                {"type": "assistant", "message": {"id": "b", "model": "sonnet", "usage": {"output_tokens": 4, "input_tokens": 0}}},
            ]
            rows[0]["message"]["content"] = [
                {"type": "tool_use", "name": "Read", "id": "tool_a", "input": {"file_path": "/private/first.md"}},
                {"type": "tool_use", "name": "Read", "id": "tool_b", "input": {"file_path": "/private/first.md"}},
            ]
            file.write_text("\n".join(map(json.dumps, rows)) + "\n{")
            result = usage.summarize([file, file])
            self.assertEqual(result["invalid_json_lines"], 2)
            self.assertEqual(result["read_calls"], 2)
            self.assertEqual(result["distinct_read_files"], 1)
            self.assertEqual(result["repeated_read_calls"], 1)
            self.assertNotIn("/private/first.md", json.dumps(result))
            model = result["models"]["sonnet"]
            self.assertEqual(model["messages"], 2)
            self.assertEqual(model["counters"]["output_tokens"]["value"], 11)
            self.assertEqual(model["counters"]["input_tokens"], {"value": 0, "messages_observed": 1})
            self.assertIsNone(model["counters"]["reasoning_tokens"]["value"])


if __name__ == "__main__":
    unittest.main()
