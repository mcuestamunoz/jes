"""Per-branch Engineering State paths, migration, and git edge cases."""

from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from jes.branch import branch_decode, branch_encode, detect_branch
from jes.cli import main
from jes.state import (
    legacy_history_path,
    legacy_state_path,
    history_path_for_state,
    resolve_state_path,
)


def _git(args: list[str], cwd: Path) -> None:
    subprocess.run(["git"] + args, cwd=cwd, check=True, capture_output=True, text=True)


class BranchEncodingTests(unittest.TestCase):
    def test_slash_branch_round_trip(self) -> None:
        name = "cursor/per-branch-state-c9fb"
        enc = branch_encode(name)
        self.assertEqual(enc, "cursor%2Fper-branch-state-c9fb")
        self.assertEqual(branch_decode(enc), name)

    def test_distinct_branches_distinct_files(self) -> None:
        a = branch_encode("feature/a")
        b = branch_encode("feature__a")
        self.assertNotEqual(a, b)


class PerBranchStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self._cwd = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)
        self.root = Path(self.tmp.name)
        _git(["init"], self.root)
        _git(["config", "user.email", "test@example.com"], self.root)
        _git(["config", "user.name", "test"], self.root)
        _git(["checkout", "-b", "main"], self.root)

    def tearDown(self) -> None:
        os.chdir(self._cwd)
        self.tmp.cleanup()

    def test_two_branches_keep_independent_state(self) -> None:
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["state", "new", "--mode", "Explore", "--intent", "on main"]), 0)
        main_path = resolve_state_path(root=str(self.root), branch="main")
        self.assertTrue(main_path.is_file())

        _git(["checkout", "-b", "feature/work"], self.root)
        feature_path = resolve_state_path(root=str(self.root))
        self.assertNotEqual(main_path, feature_path)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["state", "new", "--mode", "Plan", "--intent", "on feature"]), 0)
        self.assertTrue(feature_path.is_file())
        self.assertEqual(json.loads(main_path.read_text())["cycle_intent"], "on main")
        self.assertEqual(json.loads(feature_path.read_text())["cycle_intent"], "on feature")

    def test_branch_flag_overrides_git(self) -> None:
        path = resolve_state_path(root=str(self.root), branch="ci-pinned")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["state", "new", "--mode", "Design", "--branch", "ci-pinned"]), 0)
        self.assertTrue(path.is_file())
        self.assertEqual(path.name, f"{branch_encode('ci-pinned')}.json")

    def test_jes_branch_env_overrides_git(self) -> None:
        os.environ["JES_BRANCH"] = "from-env"
        self.addCleanup(os.environ.pop, "JES_BRANCH", None)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["state", "new", "--mode", "Model"]), 0)
        path = resolve_state_path(root=str(self.root))
        self.assertEqual(path.name, f"{branch_encode('from-env')}.json")

    def test_detached_head_uses_short_sha(self) -> None:
        _git(["commit", "--allow-empty", "-m", "seed"], self.root)
        head = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        _git(["checkout", head], self.root)
        key = detect_branch(self.root)
        self.assertEqual(key, f"detached-{head}")

    def test_legacy_requires_migrate_before_read(self) -> None:
        legacy = legacy_state_path(self.root)
        legacy.parent.mkdir(parents=True)
        doc = {
            "schema_version": "1.0",
            "cycle_intent": "legacy cycle",
            "scope": "x",
            "execution_status": "active",
            "current_mode": "Plan",
            "movement_trigger": None,
            "relevant_workflow_phases": [],
            "applicable_rules": [],
            "required_artifacts": [],
            "open_questions": [],
            "active_operation": None,
            "authority_gates": [],
            "coherence_checklist": None,
            "updated_at": "2026-08-05T17:18:16Z",
        }
        legacy.write_text(json.dumps(doc), encoding="utf-8")
        hist = legacy_history_path(self.root)
        line = '{"timestamp":"2020-01-01T00:00:00+00:00","from_mode":null,"to_mode":"Plan","wo_id":null,"reason":null,"git_commit":null,"artifacts":{"contract":null,"report":null,"tests":null}}\n'
        hist.write_text(line, encoding="utf-8")

        canonical = resolve_state_path(root=str(self.root), branch="main")
        self.assertFalse(canonical.is_file())

        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["check"]), 2)
        self.assertIn("state file not found", buf.getvalue())
        self.assertIn("jes state migrate", buf.getvalue())

        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["state", "migrate"]), 0)
        self.assertTrue(canonical.is_file())
        branch_hist = history_path_for_state(canonical)
        self.assertTrue(branch_hist.is_file())
        self.assertIn(line.strip(), branch_hist.read_text())
        self.assertTrue(legacy.is_file())

        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["check"]), 0)
        self.assertIn("VALID", buf.getvalue())

    def test_non_git_uses_default_key(self) -> None:
        plain = tempfile.TemporaryDirectory()
        os.chdir(plain.name)
        self.addCleanup(plain.cleanup)
        self.assertEqual(detect_branch(Path(plain.name)), "default")
        path = resolve_state_path(root=plain.name)
        self.assertEqual(path.name, f"{branch_encode('default')}.json")

    def test_migrate_refuses_without_legacy(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["state", "migrate"]), 2)
        self.assertIn("legacy state file not found", buf.getvalue())


if __name__ == "__main__":
    unittest.main()