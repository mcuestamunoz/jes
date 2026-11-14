"""jes v1.6.0: close, rename, gates, orphans, changelog Requirements."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from jes.branch import archive_dir, branch_encode
from jes.check import check_path
from jes.cli import main
from jes.state import history_path_for_state, is_archived_state_path, resolve_state_path


def _git(args: list[str], cwd: Path) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class V160Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._cwd = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)
        self.root = Path(self.tmp.name)
        _git(["init"], self.root)
        _git(["config", "user.email", "test@example.com"], self.root)
        _git(["config", "user.name", "test"], self.root)
        _git(["checkout", "-b", "main"], self.root)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["state", "new", "--mode", "Explore", "--intent", "main trunk"]), 0)

    def tearDown(self) -> None:
        os.chdir(self._cwd)
        self.tmp.cleanup()

    def _feature_branch(self) -> None:
        _git(["checkout", "-b", "feature/work"], self.root)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                main(["state", "interpret", "--message", "Feature cycle", "--mode", "Plan"]),
                0,
            )

    def test_gate_list_and_clear(self) -> None:
        self._feature_branch()
        path = resolve_state_path(root=str(self.root))
        data = json.loads(path.read_text(encoding="utf-8"))
        data["authority_gates"] = ["Engineer merge", "Design sign-off"]
        data["execution_status"] = "awaiting_approval"
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["gate", "list"])
        self.assertEqual(rc, 0)
        self.assertIn("AUTHORITY_GATES", buf.getvalue())
        self.assertIn("Engineer merge", buf.getvalue())

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["gate", "clear", "no-such-gate", "--reason", "mistake"])
        self.assertEqual(rc, 2)
        self.assertIn("unknown authority gate", buf.getvalue())

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["gate", "clear", "Engineer merge", "--reason", "Engineer approved merge"])
        self.assertEqual(rc, 0)
        self.assertIn("GATE_CLEARED", buf.getvalue())
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["authority_gates"], ["Design sign-off"])
        hist = history_path_for_state(path)
        last = json.loads(hist.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(last["event"], "gate_cleared")
        self.assertEqual(last["gate"], "Engineer merge")
        self.assertEqual(last["reason"], "Engineer approved merge")

    def test_close_archives_and_refuses_main(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "close", "--reason", "not allowed on main"])
        self.assertEqual(rc, 2)
        self.assertIn("refusing close on branch main", buf.getvalue())

        self._feature_branch()
        feature_path = resolve_state_path(root=str(self.root))
        data = json.loads(feature_path.read_text(encoding="utf-8"))
        data["execution_status"] = "active"
        data["current_mode"] = "Validate"
        data["coherence_checklist"] = ["code", "tests", "docs", "contracts", "workflow"]
        feature_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "close", "--reason", "PR merged"])
        self.assertEqual(rc, 0)
        self.assertIn("CLOSED", buf.getvalue())
        self.assertFalse(feature_path.is_file())
        archived = archive_dir(self.root) / f"{branch_encode('feature/work')}.json"
        self.assertTrue(archived.is_file())
        self.assertTrue(is_archived_state_path(archived))

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "show", "--state", str(archived)])
        self.assertEqual(rc, 2)
        self.assertIn("archived state is not live", buf.getvalue())

        main_path = resolve_state_path(root=str(self.root), branch="main")
        main_hist = history_path_for_state(main_path).read_text(encoding="utf-8")
        self.assertIn("branch_closed", main_hist)

    def test_close_refuses_missing_target(self) -> None:
        plain = tempfile.TemporaryDirectory()
        root = Path(plain.name)
        _git(["init"], root)
        _git(["config", "user.email", "t@e.com"], root)
        _git(["config", "user.name", "t"], root)
        _git(["checkout", "-b", "feature/x"], root)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["state", "new", "--mode", "Explore", "--root", str(root)]), 0)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "close", "--reason", "done", "--into", "main", "--root", str(root)])
        self.assertEqual(rc, 2)
        self.assertIn("target branch state not found", buf.getvalue())
        plain.cleanup()

    def test_state_rename(self) -> None:
        old_path = resolve_state_path(root=str(self.root), branch="feature/old")
        new_path = resolve_state_path(root=str(self.root), branch="feature/new")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                main(["state", "new", "--mode", "Plan", "--branch", "feature/old", "--intent", "x"]),
                0,
            )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "rename", "feature/old", "feature/new"])
        self.assertEqual(rc, 0)
        self.assertIn("RENAMED", buf.getvalue())
        self.assertFalse(old_path.is_file())
        self.assertTrue(new_path.is_file())

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "rename", "feature/missing", "feature/else"])
        self.assertEqual(rc, 2)
        self.assertIn("source state not found", buf.getvalue())

        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                main(["state", "new", "--mode", "Explore", "--branch", "feature/other"]),
                0,
            )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "rename", "feature/new", "feature/other"])
        self.assertEqual(rc, 2)
        self.assertIn("target state already exists", buf.getvalue())

    def test_orphan_warning_does_not_fail_check(self) -> None:
        orphan = resolve_state_path(root=str(self.root), branch="deleted/branch")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["state", "new", "--mode", "Explore", "--branch", "deleted/branch"]), 0)
        self.assertTrue(orphan.is_file())
        main_path = resolve_state_path(root=str(self.root), branch="main")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = check_path(main_path, root=str(self.root))
        self.assertEqual(rc, 0)
        text = buf.getvalue()
        self.assertIn("VALID", text)
        self.assertIn("WARNING: orphan state file", text)
        self.assertIn("deleted/branch", text)


class ChangelogRequirementsTest(unittest.TestCase):
    def test_latest_changelog_python_matches_pyproject(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        changelog = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
        pyproject = (repo / "pyproject.toml").read_text(encoding="utf-8")
        m_req = re.search(r"requires-python\s*=\s*\"([^\"]+)\"", pyproject)
        self.assertIsNotNone(m_req)
        requires = m_req.group(1)
        versions = re.findall(r"^## (v[\d.]+)", changelog, flags=re.MULTILINE)
        self.assertTrue(versions)
        latest = versions[0]
        if latest == "Unreleased":
            latest = versions[1] if len(versions) > 1 else latest
        section_pat = rf"^## {re.escape(latest)}[^\n]*\n(.*?)(?=^## |\Z)"
        section_m = re.search(section_pat, changelog, flags=re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(section_m, f"missing section for {latest}")
        section = section_m.group(1)
        self.assertIn("### Requirements", section)
        req_block = section.split("### Requirements", 1)[1]
        req_block = req_block.split("###", 1)[0]
        self.assertIn(requires.replace(">=", ""), req_block)
        self.assertRegex(req_block, r"Python.*>=\s*3\.\d+")


if __name__ == "__main__":
    unittest.main()