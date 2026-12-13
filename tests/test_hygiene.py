"""Block 3 (require_state_before_code) and Block 4 (init, prune, require_state)."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from jes.check import check_path
from jes.cli import main
from test_evidence import git, state
from test_policy import commit, write


def cli(*argv: str) -> tuple[int, str]:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = main(list(argv))
    return code, buffer.getvalue()


class RepoCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "user.name", "test")
        git(self.repo, "config", "commit.gpgsign", "false")
        write(self.repo, "app.py", "x = 1\n")
        commit(self.repo, "base")
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("JES_BASE", None)
        os.environ.pop("JES_BRANCH", None)

    def check(self, branch: str = "feature") -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = check_path(self.repo / ".jes" / "state" / f"{branch}.json", root=self.repo)
        return code, buffer.getvalue()

    def policy(self, **rules: object) -> None:
        write(self.repo, ".jes/policy.json", json.dumps({"version": "1", **rules}))
        commit(self.repo, "policy")

    def state_file(self, branch: str = "feature") -> None:
        write(self.repo, f".jes/state/{branch}.json", json.dumps(state()))


class StateBeforeCodeTests(RepoCase):
    def start(self) -> None:
        git(self.repo, "checkout", "-b", "feature")
        self.policy(require_state_before_code=True)

    def test_passes_when_state_precedes_code(self) -> None:
        self.start()
        self.state_file()
        commit(self.repo, "state")
        write(self.repo, "app.py", "x = 2\n")
        commit(self.repo, "code")
        self.assertEqual(self.check()[0], 0)

    def test_passes_on_single_commit(self) -> None:
        self.start()
        self.state_file()
        write(self.repo, "app.py", "x = 2\n")
        commit(self.repo, "squash")
        self.assertEqual(self.check()[0], 0)

    def test_fails_when_code_precedes_state(self) -> None:
        self.start()
        write(self.repo, "app.py", "x = 2\n")
        commit(self.repo, "code")
        self.state_file()
        commit(self.repo, "state")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("POLICY", out)
        self.assertIn("require_state_before_code", out)

    def test_fails_when_state_never_committed_but_code_was(self) -> None:
        self.start()
        write(self.repo, "app.py", "x = 2\n")
        commit(self.repo, "code")
        self.state_file()
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("no commit in the branch adds", out)

    def test_default_is_off(self) -> None:
        git(self.repo, "checkout", "-b", "feature")
        self.policy(require_state_before_code=False)
        write(self.repo, "app.py", "x = 2\n")
        commit(self.repo, "code")
        self.state_file()
        commit(self.repo, "state")
        self.assertEqual(self.check()[0], 0)


class RequireStateTests(RepoCase):
    def test_false_checks_policy_without_state_file(self) -> None:
        git(self.repo, "checkout", "-b", "feature")
        self.policy(require_state=False, scope_globs=["src/**"])
        write(self.repo, "app.py", "x = 2\n")
        commit(self.repo, "code")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("scope_globs", out)

    def test_false_passes_clean_diff_without_state_file(self) -> None:
        git(self.repo, "checkout", "-b", "feature")
        self.policy(require_state=False, scope_globs=["**"])
        write(self.repo, "app.py", "x = 2\n")
        commit(self.repo, "code")
        self.assertEqual(self.check()[0], 0)

    def test_false_enforces_required_commands(self) -> None:
        git(self.repo, "checkout", "-b", "feature")
        self.policy(require_state=False, required_commands=["true"])
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("required_commands", out)

    def test_default_still_requires_state_file(self) -> None:
        git(self.repo, "checkout", "-b", "feature")
        self.policy(scope_globs=["**"])
        code, out = self.check()
        self.assertEqual(code, 2)
        self.assertIn("state file not found", out)

    def test_explicit_true_requires_state_file(self) -> None:
        git(self.repo, "checkout", "-b", "feature")
        self.policy(require_state=True)
        self.assertEqual(self.check()[0], 2)


class InitTests(RepoCase):
    def test_creates_gitignore_and_is_idempotent(self) -> None:
        self.assertEqual(cli("init", "--root", str(self.repo))[0], 0)
        gitignore = self.repo / ".jes" / ".gitignore"
        self.assertIn("artifacts/", gitignore.read_text().splitlines())
        first = gitignore.read_text()
        code, out = cli("init", "--root", str(self.repo))
        self.assertEqual(code, 0)
        self.assertEqual(gitignore.read_text(), first)
        self.assertIn("unchanged", out)
        self.assertFalse((self.repo / ".jes" / "policy.json").exists())

    def test_keeps_existing_entries_and_tracked_files(self) -> None:
        write(self.repo, ".jes/artifacts/report.md", "r\n")
        write(self.repo, ".jes/.gitignore", "custom/\n")
        commit(self.repo, "artifacts")
        cli("init", "--root", str(self.repo))
        self.assertEqual(
            (self.repo / ".jes" / ".gitignore").read_text().splitlines(), ["custom/", "artifacts/"]
        )
        self.assertTrue((self.repo / ".jes/artifacts/report.md").is_file())

    def test_with_policy_creates_valid_template_once(self) -> None:
        cli("init", "--root", str(self.repo), "--with-policy")
        policy = self.repo / ".jes" / "policy.json"
        self.assertEqual(json.loads(policy.read_text())["version"], "1")
        policy.write_text(json.dumps({"version": "1", "max_lines": []}))
        cli("init", "--root", str(self.repo), "--with-policy")
        self.assertIn("max_lines", policy.read_text())
        from jes.policy import load_policy

        self.assertEqual(load_policy(policy)[1], [])


class PruneTests(RepoCase):
    def setUp(self) -> None:
        super().setUp()
        git(self.repo, "branch", "active/one")
        for stem in ("main", "active%2Fone", "gone%2Fold", "gone"):
            write(self.repo, f".jes/state/{stem}.json", json.dumps(state()))
            write(self.repo, f".jes/state/{stem}.history.jsonl", "{}\n")
        write(self.repo, ".jes/state/archive/older.json", "{}")
        self.dir = self.repo / ".jes" / "state"

    def test_dry_run_is_default_and_deletes_nothing(self) -> None:
        before = sorted(p.name for p in self.dir.iterdir())
        code, out = cli("prune", "--root", str(self.repo))
        self.assertEqual(code, 0)
        self.assertIn("would archive: .jes/state/gone%2Fold.json", out)
        self.assertNotIn("main", out)
        self.assertNotIn("active", out)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), before)
        self.assertEqual(cli("prune", "--root", str(self.repo), "--dry-run")[0], 0)

    def test_apply_archives_orphans_only(self) -> None:
        code, _ = cli("prune", "--root", str(self.repo), "--apply")
        self.assertEqual(code, 0)
        for kept in ("main", "active%2Fone"):
            self.assertTrue((self.dir / f"{kept}.json").is_file())
            self.assertTrue((self.dir / f"{kept}.history.jsonl").is_file())
        archived = {p.name for p in (self.dir / "archive").iterdir()}
        self.assertEqual(
            archived,
            {
                "older.json",
                "gone%2Fold.json",
                "gone%2Fold.history.jsonl",
                "gone.json",
                "gone.history.jsonl",
            },
        )
        self.assertFalse((self.dir / "gone.json").exists())
        self.assertEqual(cli("prune", "--root", str(self.repo), "--apply")[1].strip(), "nothing to prune")

    def test_apply_delete_removes_orphans(self) -> None:
        self.assertEqual(cli("prune", "--root", str(self.repo), "--apply", "--delete")[0], 0)
        self.assertFalse((self.dir / "gone%2Fold.json").exists())
        self.assertFalse((self.dir / "gone.history.jsonl").exists())
        self.assertFalse((self.dir / "archive" / "gone.json").exists())
        self.assertTrue((self.dir / "main.json").is_file())
        self.assertTrue((self.dir / "active%2Fone.json").is_file())
        self.assertTrue((self.dir / "archive" / "older.json").is_file())

    def test_delete_requires_apply(self) -> None:
        code, _ = cli("prune", "--root", str(self.repo), "--delete")
        self.assertEqual(code, 2)
        self.assertTrue((self.dir / "gone.json").is_file())


if __name__ == "__main__":
    unittest.main()
