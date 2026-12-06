import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import pilot
import review

ROOT = Path(__file__).resolve().parent


class PilotTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "--initial-branch=fixture")
        self.git("config", "user.name", "Pilot Test")
        self.git("config", "user.email", "review-pilot@example.test")
        self.git("config", "commit.gpgsign", "false")
        self.git("commit", "--allow-empty", "-qm", "Base")
        self.base = self.git("rev-parse", "HEAD")
        (self.repo / "example.ts").write_text("".join(f"export const i{i} = {i};\n" for i in range(120)))
        self.git("add", ".")
        self.git("commit", "-qm", "Wide change")
        self.head = self.git("rev-parse", "HEAD")
        self.packet = self.root / "handoff.json"
        self.fixtures = self.root / "responses"
        self.fixtures.mkdir()

    def git(self, *args):
        return review.git(self.repo, *args).decode().strip()

    def prepare(self):
        return pilot.prepare(self.repo, self.base, self.head, "Pilot acceptance criteria", self.packet, True)

    def fixture(self, name, covered, findings=(), complete=True):
        (self.fixtures / f"{name}.json").write_text(json.dumps({
            "reviewer": f"fixture-{name}",
            "review": {"complete": complete, "covered": covered, "findings": list(findings)},
        }))

    def test_restart_runs_only_the_lane_without_a_receipt(self):
        self.prepare()
        self.prepare()
        self.fixture("behavior", ["correctness", "contracts"])
        first = pilot.run(self.repo, self.packet, self.fixtures, 1)
        self.assertEqual(first["launched"], ["behavior"])
        self.assertEqual(first["pending"], ["evidence"])
        (self.fixtures / "behavior.json").unlink()
        self.fixture("evidence", ["tests", "docs"])
        resumed = pilot.run(self.repo, self.packet, self.fixtures, 2)
        self.assertEqual(resumed["launched"], ["evidence"])
        self.assertEqual(resumed["state"], "complete")
        self.assertEqual(pilot.run(self.repo, self.packet, self.fixtures, 2)["launched"], [])

    def test_invalid_or_incomplete_handback_stays_pending(self):
        self.prepare()
        self.fixture("behavior", ["correctness"], complete=False)
        with self.assertRaisesRegex(ValueError, "did not attest"):
            pilot.run(self.repo, self.packet, self.fixtures, 1)
        self.fixture("behavior", ["correctness"])
        with self.assertRaisesRegex(ValueError, "every assigned slice"):
            pilot.run(self.repo, self.packet, self.fixtures, 1)
        self.fixture("behavior", ["correctness", "contracts"], [{"severity": "real", "evidence": "example.ts:1 fails"}])
        self.assertEqual(pilot.run(self.repo, self.packet, self.fixtures, 1)["state"], "changes-requested")

    def test_handoff_refuses_stale_head_and_changed_task(self):
        self.prepare()
        with self.assertRaisesRegex(ValueError, "different inputs"):
            pilot.prepare(self.repo, self.base, self.head, "Changed estimate", self.packet, True)
        packet = json.loads(self.packet.read_text())
        self.packet.write_text(json.dumps(packet | {"task": "tampered"}))
        with self.assertRaisesRegex(ValueError, "pinned task brief changed"):
            pilot.run(self.repo, self.packet, self.fixtures, 1)
        self.packet.write_text(json.dumps(packet))
        self.git("commit", "--allow-empty", "-qm", "New head")
        with self.assertRaisesRegex(ValueError, "clean item worktree"):
            pilot.run(self.repo, self.packet, self.fixtures, 1)

    def test_fixture_gate_cannot_be_used_on_a_checkout_with_an_origin(self):
        self.git("remote", "add", "origin", str(self.root))
        with self.assertRaisesRegex(ValueError, "disposable repository"):
            self.prepare()
        self.assertFalse(self.packet.exists())

    def test_missing_full_stamp_refuses_real_handoff(self):
        with patch("pilot.finish_gate"), self.assertRaisesRegex(ValueError, "matching pnpm verify"):
            pilot.prepare(self.repo, self.base, self.head, "Task", self.packet, False)

    def test_real_handoff_checks_exact_gate_manifest(self):
        stamp = ROOT.parent / "backlog-vault/verify-stamp.ts"
        manifest = self.root / "start-manifest.json"
        subprocess.run(["node", str(stamp), "begin", str(manifest)], cwd=self.repo, check=True)
        subprocess.run(["node", str(stamp), "end", str(manifest), "all", "0"], cwd=self.repo, check=True, capture_output=True)
        with patch("pilot.finish_gate") as gate:
            prepared = pilot.prepare(self.repo, self.base, self.head, "Task", self.packet, False)
            pilot.prepare(self.repo, self.base, self.head, "Task", self.packet, False)
            gate.assert_called_once_with(self.repo)
        self.assertEqual(prepared["mode"], "all")
        with self.assertRaisesRegex(ValueError, "disposable fixture"):
            pilot.run(self.repo, self.packet, self.fixtures, 1)
        (self.repo / "extra.ts").write_text("export const extra = 1;\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Changed tree")
        with patch("pilot.finish_gate"), self.assertRaisesRegex(ValueError, "matching pnpm verify"):
            pilot.prepare(self.repo, self.base, self.git("rev-parse", "HEAD"), "Task", self.root / "new.json", False)

    def test_symphony_hook_needs_completed_head_then_publishes_once(self):
        # Invoke the exact hook of the pinned config, using a fixture repo and no trackers.
        workflow = (ROOT / "symphony/WORKFLOW.md").read_text()
        hook = workflow.split("    after_run: |\n", 1)[1].split("\nagent:", 1)[0]
        (self.root / "task.md").write_text("Review the committed fixture.")
        env = os.environ | {"BT_PILOT_TOOLS": str(ROOT), "BT_PILOT_DIR": str(self.root)}
        subprocess.run(["bash", "-ec", hook], cwd=self.repo, env=env, check=True)
        self.assertFalse(self.packet.exists())
        self.assertTrue((self.root / "hook-without-completion").exists())
        (self.root / "completed-head").write_text(self.head)
        subprocess.run(["bash", "-ec", hook], cwd=self.repo, env=env, check=True, capture_output=True)
        self.assertEqual(json.loads(self.packet.read_text())["head"], self.head)
        subprocess.run(["bash", "-ec", hook], cwd=self.repo, env=env, check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
