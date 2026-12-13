"""jes run (mechanical evidence), policy required_commands, and jes check --strict."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from jes.check import check_path
from jes.cli import main
from test_evidence import git, state
from test_policy import commit, write

PASS = f"{sys.executable} -c \"print('ok')\""
FAIL = f"{sys.executable} -c \"import sys; sys.exit(3)\""


class Repo(unittest.TestCase):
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
        git(self.repo, "checkout", "-b", "feature")
        write(self.repo, ".jes/state/feature.json", json.dumps(state()))
        commit(self.repo, "state")
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("JES_BASE", None)
        os.environ.pop("JES_BRANCH", None)

    @property
    def history(self) -> Path:
        return self.repo / ".jes" / "state" / "feature.history.jsonl"

    def jes(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([*argv, "--root", str(self.repo), "--branch", "feature"] if argv[0] != "run" else
                        ["run", "--root", str(self.repo), "--branch", "feature", "--", *argv[1:]])
        return code, out.getvalue(), err.getvalue()

    def run_cmd(self, command: str) -> int:
        import shlex

        return self.jes("run", *shlex.split(command))[0]

    def records(self) -> list[dict]:
        return [json.loads(line) for line in self.history.read_text().splitlines()]

    def policy(self, commands: list, **extra: object) -> None:
        write(self.repo, ".jes/policy.json", json.dumps({"version": "1", "required_commands": commands, **extra}))
        commit(self.repo, "policy")

    def check(self, strict: bool = False) -> tuple[int, str]:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = check_path(self.repo / ".jes" / "state" / "feature.json", root=self.repo, strict=strict)
        return code, buffer.getvalue()


class RunTests(Repo):
    def test_success_records_evidence(self) -> None:
        code, out, _ = self.jes("run", sys.executable, "-c", "print('ok')")
        self.assertEqual(code, 0)
        self.assertEqual(out, "ok\n")
        (row,) = self.records()
        head = os.popen(f"git -C {self.repo} rev-parse HEAD").read().strip()
        self.assertEqual(row["kind"], "mechanical_evidence")
        self.assertEqual(row["exit_code"], 0)
        self.assertEqual(row["git_commit"], head)
        self.assertIs(row["dirty"], False)
        self.assertEqual(row["output_sha256"], hashlib.sha256(b"ok\n").hexdigest())
        self.assertTrue(row["timestamp"].endswith("Z"))
        self.assertIn("-c", row["command"])

    def test_failure_propagates_exit_code_and_stderr(self) -> None:
        code, _, err = self.jes("run", sys.executable, "-c", "import sys; sys.stderr.write('bad'); sys.exit(3)")
        self.assertEqual(code, 3)
        self.assertEqual(err, "bad")
        self.assertEqual(self.records()[0]["exit_code"], 3)

    def test_dirty_tree_is_recorded(self) -> None:
        write(self.repo, "app.py", "x = 2\n")
        self.assertEqual(self.run_cmd(PASS), 0)
        self.assertIs(self.records()[0]["dirty"], True)

    def test_history_alone_does_not_make_tree_dirty(self) -> None:
        self.run_cmd(PASS)
        self.run_cmd(PASS)
        self.assertEqual([r["dirty"] for r in self.records()], [False, False])

    def test_no_shell_interpretation(self) -> None:
        code, out, _ = self.jes("run", "echo", "a;", "touch", "pwned")
        self.assertEqual(code, 0)
        self.assertEqual(out, "a; touch pwned\n")
        self.assertFalse((self.repo / "pwned").exists())

    def test_missing_command_and_empty_usage(self) -> None:
        self.assertEqual(self.jes("run", "definitely-not-a-command-jes")[0], 127)
        self.assertEqual(self.jes("run")[0], 2)

    def test_existing_history_lines_stay_readable(self) -> None:
        self.history.write_text('{"from_mode": null, "to_mode": "Explore"}\n')
        self.run_cmd(PASS)
        self.assertEqual(len(self.records()), 2)
        code, out, _ = self.jes("state", "show", "--history")
        self.assertEqual(code, 0)
        self.assertIn("mechanical_evidence", out)


class RequiredCommandsTests(Repo):
    def test_passes_on_clean_head_with_exit_zero(self) -> None:
        self.policy([PASS], base="main")
        self.run_cmd(PASS)
        self.assertEqual(self.check()[0], 0)

    def test_object_rules_pass(self) -> None:
        self.policy([{"name": "unit", "command": PASS}], base="main")
        self.run_cmd(PASS)
        self.assertEqual(self.check()[0], 0)

    def test_missing_evidence_fails(self) -> None:
        self.policy([PASS], base="main")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("POLICY", out)
        self.assertIn("no `jes run` evidence", out)

    def test_failed_command_fails(self) -> None:
        self.policy([FAIL], base="main")
        self.run_cmd(FAIL)
        code, out = self.check()
        self.assertEqual((code, "exited 3" in out), (1, True))

    def test_latest_record_wins(self) -> None:
        self.policy([FAIL], base="main")
        self.run_cmd(FAIL)
        self.assertEqual(self.check()[0], 1)

    def test_dirty_run_fails(self) -> None:
        self.policy([PASS], base="main")
        write(self.repo, "app.py", "x = 2\n")
        self.run_cmd(PASS)
        git(self.repo, "checkout", "app.py")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("dirty tree", out)

    def test_later_commit_fails(self) -> None:
        self.policy([PASS], base="main")
        self.run_cmd(PASS)
        write(self.repo, "app.py", "x = 3\n")
        commit(self.repo, "code moved on")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("HEAD is", out)

    def test_committing_only_state_history_keeps_evidence(self) -> None:
        self.policy([PASS], base="main")
        self.run_cmd(PASS)
        commit(self.repo, "record evidence")
        self.assertEqual(self.check()[0], 0)

    def test_policy_with_only_required_commands_needs_no_base(self) -> None:
        self.policy([PASS])
        self.run_cmd(PASS)
        self.assertEqual(self.check()[0], 0)

    def test_bad_required_commands_schema(self) -> None:
        write(self.repo, ".jes/policy.json", json.dumps({"version": "1", "required_commands": [""]}))
        commit(self.repo, "bad")
        self.assertEqual(self.check()[0], 1)


class StrictTests(Repo):
    def test_strict_reruns_live_without_records(self) -> None:
        self.policy([PASS])
        self.assertEqual(self.check(strict=True)[0], 0)
        self.assertFalse(self.history.exists())

    def test_strict_fails_when_rerun_fails_despite_old_green_record(self) -> None:
        marker = self.repo / "marker"
        script = f"{sys.executable} -c \"import sys,pathlib; sys.exit(0 if not pathlib.Path('marker').exists() else 4)\""
        self.policy([script])
        self.run_cmd(script)
        self.assertEqual(self.check()[0], 0)
        marker.write_text("x")
        git(self.repo, "add", "-A")
        git(self.repo, "reset", "-q", "marker")
        code, out = self.check(strict=True)
        self.assertEqual(code, 1)
        self.assertIn("strict rerun", out)

    def test_strict_failure(self) -> None:
        self.policy([FAIL])
        code, out = self.check(strict=True)
        self.assertEqual((code, "POLICY" in out), (1, True))

    def test_strict_cli_flag(self) -> None:
        self.policy([PASS])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["check", "--strict", "--root", str(self.repo), "--branch", "feature"])
        self.assertEqual(code, 0)


class BackCompatTests(Repo):
    def test_no_policy_file(self) -> None:
        self.assertEqual(self.check()[0], 0)
        self.assertEqual(self.check(strict=True)[0], 0)

    def test_policy_without_required_commands(self) -> None:
        write(self.repo, ".jes/policy.json", json.dumps({"version": "1", "base": "main"}))
        commit(self.repo, "policy")
        self.assertEqual(self.check()[0], 0)
        self.assertEqual(self.check(strict=True)[0], 0)

    def test_policy_without_commands_still_needs_base(self) -> None:
        write(self.repo, ".jes/policy.json", json.dumps({"version": "1", "base": "nope"}))
        commit(self.repo, "policy")
        self.assertEqual(self.check()[0], 1)


if __name__ == "__main__":
    unittest.main()
