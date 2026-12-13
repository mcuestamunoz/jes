"""Optional .jes/policy.json evaluated by jes check on the real git diff."""

from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from jes.check import check_path
from jes.policy import glob_to_regex, load_policy, matches
from test_evidence import git, state


def run_check(repo: Path) -> tuple[int, str]:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = check_path(repo / ".jes" / "state" / "feature.json", root=repo)
    return code, buffer.getvalue()


def write(repo: Path, rel: str, text: str) -> None:
    target = repo / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def commit(repo: Path, message: str = "change") -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-m", message)


class PolicyCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "user.name", "test")
        git(self.repo, "config", "commit.gpgsign", "false")
        write(self.repo, "orchestrator.py", "a = 1\nb = 2\nc = 3\n")
        write(self.repo, "app/core.py", "x = 1\n")
        commit(self.repo, "base")
        git(self.repo, "checkout", "-b", "feature")
        write(self.repo, ".jes/state/feature.json", json.dumps(state()))
        commit(self.repo, "state")
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("JES_BASE", None)

    def policy(self, **rules: object) -> None:
        write(self.repo, ".jes/policy.json", json.dumps({"version": "1", **rules}))
        commit(self.repo, "policy")

    def change(self, rel: str, text: str) -> None:
        write(self.repo, rel, text)
        commit(self.repo, f"edit {rel}")


class BackwardCompatibilityTests(PolicyCase):
    def test_no_policy_file_behaves_as_before(self) -> None:
        self.change("orchestrator.py", "a = 1\n" * 50)
        code, out = run_check(self.repo)
        self.assertEqual(code, 0)
        self.assertIn("VALID", out)
        self.assertNotIn("POLICY", out)

    def test_policy_with_no_violation_is_valid(self) -> None:
        self.policy(frozen=[{"glob": "orchestrator.py"}])
        self.change("app/other.py", "y = 2\n")
        code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)
        self.assertIn("VALID", out)


class SchemaTests(PolicyCase):
    def load(self, document: object) -> tuple[dict | None, list[str]]:
        path = self.repo / "p.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        return load_policy(path)

    def test_minimal_policy_is_valid(self) -> None:
        policy, errors = self.load({"version": "1"})
        self.assertEqual(errors, [])
        self.assertEqual(policy, {"version": "1"})

    def test_unknown_key_rejected(self) -> None:
        _, errors = self.load({"version": "1", "extra": []})
        self.assertTrue(errors and errors[0].startswith("policy schema"))

    def test_missing_version_rejected(self) -> None:
        _, errors = self.load({"frozen": []})
        self.assertTrue(errors)

    def test_bad_frozen_mode_rejected(self) -> None:
        _, errors = self.load({"version": "1", "frozen": [{"glob": "a", "mode": "loose"}]})
        self.assertTrue(errors)

    def test_bad_regex_rejected(self) -> None:
        _, errors = self.load(
            {"version": "1", "forbidden_patterns": [{"glob": "*", "regex": "(", "message": "m"}]}
        )
        self.assertTrue(any("bad regex" in e for e in errors))

    def test_invalid_policy_fails_check(self) -> None:
        write(self.repo, ".jes/policy.json", "{not json")
        commit(self.repo, "bad policy")
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("POLICY", out)
        self.assertIn("not JSON", out)

    def test_schema_error_fails_check(self) -> None:
        write(self.repo, ".jes/policy.json", json.dumps({"version": "2"}))
        commit(self.repo, "bad policy")
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("policy schema", out)


class GlobTests(unittest.TestCase):
    def test_glob_semantics(self) -> None:
        self.assertTrue(matches("*.py", "a.py"))
        self.assertFalse(matches("*.py", "pkg/a.py"))
        self.assertTrue(matches("**/*.py", "a.py"))
        self.assertTrue(matches("**/*.py", "pkg/sub/a.py"))
        self.assertTrue(matches("src/**", "src/a/b.py"))
        self.assertFalse(matches("src/**", "other/a.py"))
        self.assertTrue(matches("a?.py", "ab.py"))
        self.assertFalse(matches("a?.py", "a/.py"))
        self.assertIsNotNone(glob_to_regex("a.b"))
        self.assertFalse(matches("a.b", "axb"))


class FrozenTests(PolicyCase):
    def test_strict_blocks_any_change(self) -> None:
        self.policy(frozen=[{"glob": "orchestrator.py", "mode": "strict"}])
        self.change("orchestrator.py", "a = 1\nb = 2\nc = 3\n# touched\n")
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("POLICY", out)
        self.assertIn("frozen: orchestrator.py changed", out)

    def test_strict_is_default_mode(self) -> None:
        self.policy(frozen=[{"glob": "orchestrator.py"}])
        self.change("orchestrator.py", "a = 1\nb = 2\nc = 4\n")
        code, _ = run_check(self.repo)
        self.assertEqual(code, 1)

    def test_delta_le_zero_blocks_growth(self) -> None:
        self.policy(frozen=[{"glob": "orchestrator.py", "mode": "delta_le_zero"}])
        self.change("orchestrator.py", "a = 1\nb = 2\nc = 3\nd = 4\n")
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("grew by 1 lines", out)

    def test_delta_le_zero_allows_shrink_and_equal(self) -> None:
        self.policy(frozen=[{"glob": "orchestrator.py", "mode": "delta_le_zero"}])
        self.change("orchestrator.py", "a = 1\nb = 3\n")
        code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)
        self.change("orchestrator.py", "a = 9\nb = 3\n")
        code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)

    def test_delta_le_zero_blocks_growth_across_commits(self) -> None:
        self.policy(frozen=[{"glob": "orchestrator.py", "mode": "delta_le_zero"}])
        self.change("orchestrator.py", "a = 1\nb = 2\nc = 3\nd = 4\n")
        self.change("orchestrator.py", "a = 1\nb = 2\nc = 3\n")
        code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)

    def test_frozen_blocks_deletion(self) -> None:
        self.policy(frozen=[{"glob": "orchestrator.py"}])
        (self.repo / "orchestrator.py").unlink()
        commit(self.repo, "rm")
        code, _ = run_check(self.repo)
        self.assertEqual(code, 1)


class MaxLinesTests(PolicyCase):
    def test_touched_file_over_limit_fails(self) -> None:
        self.policy(max_lines=[{"glob": "app/*.py", "max": 5}])
        self.change("app/core.py", "x = 1\n" * 6)
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("max_lines: app/core.py has 6 lines, limit 5", out)

    def test_new_file_over_limit_fails(self) -> None:
        self.policy(max_lines=[{"glob": "**/*.py", "max": 3}])
        self.change("app/new.py", "y = 1\n" * 4)
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("app/new.py", out)

    def test_at_limit_and_untouched_files_pass(self) -> None:
        self.policy(max_lines=[{"glob": "**/*.py", "max": 3}])
        self.change("app/core.py", "x = 1\n" * 3)
        code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)

    def test_deleted_file_is_ignored(self) -> None:
        self.policy(max_lines=[{"glob": "app/*.py", "max": 0}])
        (self.repo / "app" / "core.py").unlink()
        commit(self.repo, "rm")
        code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)


class ForbiddenPatternTests(PolicyCase):
    RULE = {"glob": "app/**", "regex": r"\bprint\(", "message": "no print in app code"}

    def test_added_line_matching_fails(self) -> None:
        self.policy(forbidden_patterns=[self.RULE])
        self.change("app/core.py", "x = 1\nprint(x)\n")
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("no print in app code", out)
        self.assertIn("app/core.py", out)

    def test_preexisting_match_is_not_reported(self) -> None:
        write(self.repo, "app/old.py", "print('legacy')\n")
        commit(self.repo, "legacy on feature before policy")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "merge", "-q", "--ff-only", "feature")
        git(self.repo, "checkout", "-q", "-b", "feature2")
        self.policy(forbidden_patterns=[self.RULE])
        self.change("app/other.py", "y = 2\n")
        write(self.repo, ".jes/state/feature.json", json.dumps(state()))
        code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)

    def test_removed_line_and_other_globs_ignored(self) -> None:
        self.policy(forbidden_patterns=[self.RULE])
        self.change("scripts/tool.py", "print('ok here')\n")
        code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)


class ScopeTests(PolicyCase):
    def test_file_outside_scope_fails(self) -> None:
        self.policy(scope_globs=["app/**"])
        self.change("orchestrator.py", "a = 2\n")
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("scope_globs: orchestrator.py", out)

    def test_inside_scope_and_jes_dir_pass(self) -> None:
        self.policy(scope_globs=["app/**"])
        self.change("app/core.py", "x = 2\n")
        write(self.repo, ".jes/artifacts/note.md", "n\n")
        commit(self.repo, "artifact")
        code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)

    def test_empty_scope_globs_blocks_all_code(self) -> None:
        self.policy(scope_globs=[])
        self.change("app/core.py", "x = 2\n")
        code, _ = run_check(self.repo)
        self.assertEqual(code, 1)


class BaseResolutionTests(PolicyCase):
    def test_configured_base_is_used(self) -> None:
        git(self.repo, "branch", "release", "HEAD")
        self.policy(base="release", frozen=[{"glob": "orchestrator.py"}])
        self.change("orchestrator.py", "a = 2\n")
        code, _ = run_check(self.repo)
        self.assertEqual(code, 1)

    def test_env_base_overrides_policy(self) -> None:
        self.policy(base="nonexistent", frozen=[{"glob": "orchestrator.py"}])
        with mock.patch.dict(os.environ, {"JES_BASE": "main"}):
            code, out = run_check(self.repo)
        self.assertEqual(code, 0, out)

    def test_unknown_base_fails_with_hint(self) -> None:
        self.policy(base="nonexistent")
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("fetch-depth: 0", out)

    def test_origin_main_is_preferred(self) -> None:
        with tempfile.TemporaryDirectory() as remote:
            git(Path(remote), "init", "--bare", "-b", "main")
            git(self.repo, "remote", "add", "origin", remote)
            git(self.repo, "push", "-q", "origin", "main")
            git(self.repo, "fetch", "-q", "origin")
            self.policy(frozen=[{"glob": "orchestrator.py"}])
            self.change("orchestrator.py", "a = 2\n")
            code, out = run_check(self.repo)
        self.assertEqual(code, 1, out)

    def test_shallow_clone_fails_clearly(self) -> None:
        self.policy(frozen=[{"glob": "orchestrator.py"}])
        self.change("app/core.py", "x = 3\n")
        with tempfile.TemporaryDirectory() as parent:
            clone = Path(parent) / "clone"
            subprocess.run(
                ["git", "clone", "-q", "--depth", "1", "--branch", "feature", self.repo.resolve().as_uri(), str(clone)],
                check=True,
                capture_output=True,
            )
            code, out = run_check(clone)
        self.assertEqual(code, 1)
        self.assertIn("fetch-depth: 0", out)

    def test_policy_failure_does_not_mask_invalid_state(self) -> None:
        self.policy(frozen=[{"glob": "orchestrator.py"}])
        write(self.repo, ".jes/state/feature.json", "{}")
        commit(self.repo, "bad state")
        code, out = run_check(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("INVALID", out)


if __name__ == "__main__":
    unittest.main()
