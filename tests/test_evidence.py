"""Optional .jes/evidence.json comparison in jes check."""

from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from jes.check import check_path


def state() -> dict:
    return {
        "schema_version": "1.0",
        "cycle_intent": "Implement feature X",
        "scope": "feature X only",
        "execution_status": "active",
        "current_mode": "Explore",
        "movement_trigger": None,
        "relevant_workflow_phases": [],
        "applicable_rules": [],
        "required_artifacts": [],
        "open_questions": [],
        "active_operation": None,
        "authority_gates": [],
        "coherence_checklist": None,
        "updated_at": "2026-11-17T12:00:00Z",
    }


def git(repo: Path, *args: str) -> None:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
    )
    subprocess.run(["git", *args], cwd=repo, check=True, env=env, capture_output=True)


def init_repo(root: Path) -> None:
    git(root, "init", "-b", "feature")
    git(root, "config", "user.email", "test@example.com")
    git(root, "config", "user.name", "test")


MANIFEST = {
    "rules": [
        {"glob": ".jes/artifacts/investigation_contract_*.md", "mode": "Explore"},
        {"glob": ".jes/artifacts/investigation_review_*.md", "mode": "Decide"},
    ]
}


class EvidenceCheckTests(unittest.TestCase):
    def test_no_manifest_stays_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root)
            path = root / ".jes" / "state" / "feature.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(state()), encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "state")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(check_path(path), 0)
            self.assertIn("VALID", buf.getvalue())

    def test_newer_proof_exits_stale_and_names_the_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root)
            path = root / ".jes" / "state" / "feature.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(state()), encoding="utf-8")
            (root / ".jes" / "evidence.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "state")
            proof = root / ".jes" / "artifacts" / "investigation_review_b0.md"
            proof.parent.mkdir(parents=True)
            proof.write_text("review", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "review")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(check_path(path), 1)
            text = buf.getvalue()
            self.assertIn("STALE", text)
            self.assertIn("suggested mode: Decide", text)
            self.assertIn("--trigger evidence", text)
            self.assertIn("jes state move --mode Decide", text)

    def test_same_commit_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root)
            path = root / ".jes" / "state" / "feature.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(state()), encoding="utf-8")
            (root / ".jes" / "evidence.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
            proof = root / ".jes" / "artifacts" / "investigation_review_b0.md"
            proof.parent.mkdir(parents=True)
            proof.write_text("review", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "together")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(check_path(path), 0)
            self.assertIn("VALID", buf.getvalue())

    def test_later_state_commit_passes_even_if_mode_differs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root)
            path = root / ".jes" / "state" / "feature.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(state()), encoding="utf-8")
            (root / ".jes" / "evidence.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "state")
            proof = root / ".jes" / "artifacts" / "investigation_review_b0.md"
            proof.parent.mkdir(parents=True)
            proof.write_text("review", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "review")
            document = state()
            document["current_mode"] = "Plan"
            path.write_text(json.dumps(document), encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "move")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(check_path(path), 0)

    def test_last_rule_wins_on_the_same_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root)
            path = root / ".jes" / "state" / "feature.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(state()), encoding="utf-8")
            (root / ".jes" / "evidence.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "state")
            artifacts = root / ".jes" / "artifacts"
            artifacts.mkdir()
            (artifacts / "investigation_contract_b0.md").write_text("contract", encoding="utf-8")
            (artifacts / "investigation_review_b0.md").write_text("review", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "both")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(check_path(path), 1)
            self.assertIn("suggested mode: Decide", buf.getvalue())

    def test_main_is_not_compared(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root)
            path = root / ".jes" / "state" / "main.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(state()), encoding="utf-8")
            (root / ".jes" / "evidence.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "state")
            proof = root / ".jes" / "artifacts" / "investigation_review_b0.md"
            proof.parent.mkdir(parents=True)
            proof.write_text("review", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "review")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(check_path(path), 0)

    def test_unknown_mode_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root)
            path = root / ".jes" / "state" / "feature.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(state()), encoding="utf-8")
            bad = {"rules": [{"glob": ".jes/artifacts/*.md", "mode": "Governance"}]}
            (root / ".jes" / "evidence.json").write_text(json.dumps(bad), encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-m", "bad")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(check_path(path), 1)
            self.assertIn("unknown mode", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
