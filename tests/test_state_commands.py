"""jes state subcommands work from a directory that is not the jes repository.

Mode is an argument. The English keyword lists are not used.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stdout
from pathlib import Path

from jes.check import check_path
from jes.cli import main
from jes.state import cmd_validate


def _jes_root() -> Path:
    return Path(__file__).resolve().parents[1]


class StateCommandsFromAnotherRepo(unittest.TestCase):
    def setUp(self) -> None:
        self._cwd = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)

    def tearDown(self) -> None:
        os.chdir(self._cwd)
        self.tmp.cleanup()

    def test_directory_is_not_the_jes_repo(self) -> None:
        self.assertNotEqual(Path.cwd().resolve(), _jes_root())

    def test_new_requires_mode_and_writes_under_the_cwd(self) -> None:
        with self.assertRaises(SystemExit) as ctx:
            main(["state", "new"])
        self.assertEqual(ctx.exception.code, 2)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "new", "--mode", "Explore"])
        self.assertEqual(rc, 0)
        path = Path.cwd() / ".jes" / "state" / "engineering_state.json"
        self.assertTrue(path.is_file())
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["current_mode"], "Explore")
        self.assertEqual(saved["execution_status"], "idle")
        self.assertIn("CREATED", buf.getvalue())
        self.assertNotIn(str(_jes_root() / ".jes"), buf.getvalue())

    def test_interpret_keeps_the_declared_mode(self) -> None:
        with self.assertRaises(SystemExit) as ctx:
            main(["state", "interpret", "--message", "Write an explanation of the planner"])
        self.assertEqual(ctx.exception.code, 2)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(
                [
                    "state",
                    "interpret",
                    "--message",
                    "Write an explanation of the planner",
                    "--mode",
                    "Explore",
                    "--scope",
                    "docs only",
                ]
            )
        self.assertEqual(rc, 0)
        self.assertIn("CREATE_PERSISTED", buf.getvalue())
        saved = json.loads(
            (Path.cwd() / ".jes" / "state" / "engineering_state.json").read_text(encoding="utf-8")
        )
        # "explanation" and "planner" contain "plan". The package must not guess Plan.
        self.assertEqual(saved["current_mode"], "Explore")
        self.assertEqual(saved["execution_status"], "interpreting")

    def test_move_writes_reason_and_reads_note_as_an_alias(self) -> None:
        main(
            [
                "state",
                "interpret",
                "--message",
                "Plan the documentation update",
                "--mode",
                "Plan",
                "--scope",
                "docs only",
            ]
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(
                [
                    "state",
                    "move",
                    "--mode",
                    "Validate",
                    "--trigger",
                    "evidence",
                    "--note",
                    "from the old flag",
                ]
            )
        self.assertEqual(rc, 0)
        saved = json.loads(
            (Path.cwd() / ".jes" / "state" / "engineering_state.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            saved["movement_trigger"],
            {"type": "evidence", "reason": "from the old flag"},
        )
        self.assertNotIn("note", saved["movement_trigger"])
        self.assertIn("MOVED", buf.getvalue())

    def test_move_refuses_build_while_questions_remain(self) -> None:
        path = Path.cwd() / ".jes" / "state" / "engineering_state.json"
        path.parent.mkdir(parents=True)
        document = {
            "schema_version": "1.0",
            "cycle_intent": "Implement feature X",
            "scope": "feature X only",
            "execution_status": "active",
            "current_mode": "Plan",
            "movement_trigger": None,
            "relevant_workflow_phases": [],
            "applicable_rules": [],
            "required_artifacts": [],
            "open_questions": ["which API"],
            "active_operation": None,
            "authority_gates": [],
            "coherence_checklist": None,
            "updated_at": "2026-08-05T17:18:16Z",
        }
        path.write_text(json.dumps(document), encoding="utf-8")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(
                ["state", "move", "--mode", "Build", "--trigger", "objective", "--reason", "try"]
            )
        self.assertEqual(rc, 2)
        self.assertIn("invariant 3:", buf.getvalue())
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["current_mode"], "Plan")
        self.assertFalse((Path.cwd() / ".jes" / "state" / "history.jsonl").exists())

    def test_show_prints_the_hud(self) -> None:
        main(["state", "new", "--mode", "Design", "--intent", "Compare two shapes"])
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "show"])
        self.assertEqual(rc, 0)
        text = buf.getvalue()
        self.assertIn("Cycle", text)
        self.assertIn("Design", text)
        self.assertIn("Compare two shapes", text)

    def test_validate_is_jes_check(self) -> None:
        main(["state", "new", "--mode", "Explore", "--intent", "Look around", "--scope", "docs"])
        path = Path.cwd() / ".jes" / "state" / "engineering_state.json"
        buf_a = io.StringIO()
        buf_b = io.StringIO()
        with redirect_stdout(buf_a):
            left = main(["state", "validate"])
        with redirect_stdout(buf_b):
            right = main(["check"])
        self.assertEqual(left, 0)
        self.assertEqual(right, 0)
        self.assertEqual(buf_a.getvalue(), buf_b.getvalue())
        self.assertIn("VALID", buf_a.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(cmd_validate(path), check_path(path))

    def test_root_option_does_not_use_the_jes_tree(self) -> None:
        other = Path(self.tmp.name) / "other-project"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "new", "--mode", "Model", "--root", str(other)])
        self.assertEqual(rc, 0)
        written = other / ".jes" / "state" / "engineering_state.json"
        self.assertTrue(written.is_file())
        saved = json.loads(written.read_text(encoding="utf-8"))
        self.assertEqual(saved["current_mode"], "Model")

    def test_history_is_append_only_and_holds_pointers(self) -> None:
        history = Path.cwd() / ".jes" / "state" / "history.jsonl"
        history.parent.mkdir(parents=True)
        first = '{"timestamp":"2020-01-01T00:00:00+00:00","from_mode":null,"to_mode":"Explore","wo_id":"WO-OLD","reason":null,"git_commit":null,"artifacts":{"contract":null,"report":null,"tests":null}}\n'
        second = first.replace("WO-OLD", "WO-KEEP")
        history.write_text(first + second, encoding="utf-8")

        contract = Path.cwd() / "contract.md"
        contract.write_text("this body must not be copied into the index\n", encoding="utf-8")

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(
                [
                    "state",
                    "new",
                    "--mode",
                    "Explore",
                    "--wo",
                    "WO-1",
                    "--contract",
                    "contract.md",
                    "--report",
                    "report.md",
                    "--tests",
                    "tests/test_api.py",
                ]
            )
        self.assertEqual(rc, 0)
        lines = history.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], first.rstrip("\n"))
        self.assertEqual(lines[1], second.rstrip("\n"))
        self.assertEqual(len(lines), 3)
        row = json.loads(lines[2])
        self.assertRegex(row["timestamp"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")
        self.assertIsNone(row["from_mode"])
        self.assertEqual(row["to_mode"], "Explore")
        self.assertEqual(row["wo_id"], "WO-1")
        self.assertIsNone(row["reason"])
        self.assertIsNone(row["git_commit"])
        self.assertEqual(row["artifacts"]["contract"], "contract.md")
        self.assertEqual(row["artifacts"]["report"], "report.md")
        self.assertEqual(row["artifacts"]["tests"], "tests/test_api.py")
        self.assertNotIn("this body must not be copied", history.read_text(encoding="utf-8"))

        with redirect_stdout(io.StringIO()):
            rc = main(
                [
                    "state",
                    "move",
                    "--mode",
                    "Model",
                    "--trigger",
                    "evidence",
                    "--reason",
                    "need a model",
                    "--wo",
                    "WO-2",
                ]
            )
        self.assertEqual(rc, 0)
        lines = history.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], first.rstrip("\n"))
        self.assertEqual(lines[1], second.rstrip("\n"))
        self.assertEqual(len(lines), 4)
        moved = json.loads(lines[3])
        self.assertEqual(moved["from_mode"], "Explore")
        self.assertEqual(moved["to_mode"], "Model")
        self.assertEqual(moved["wo_id"], "WO-2")
        self.assertEqual(moved["reason"], "need a model")

        shown = io.StringIO()
        with redirect_stdout(shown):
            rc = main(["state", "show", "--history", "--wo", "WO-1"])
        self.assertEqual(rc, 0)
        body = shown.getvalue()
        self.assertIn("HISTORY", body)
        self.assertIn("WO-1", body)
        self.assertNotIn("WO-2", body)
        self.assertNotIn("WO-OLD", body)

    def test_history_file_is_not_gitignored(self) -> None:
        root = _jes_root()
        gitignore = (root / ".gitignore").read_text(encoding="utf-8")
        self.assertNotIn("history.jsonl", gitignore)
        self.assertNotIn(".jes/", gitignore)
        proc = subprocess.run(
            ["git", "check-ignore", "-q", "--", ".jes/state/history.jsonl"],
            cwd=root,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)

    def test_corrupt_state_and_history_exit_2(self) -> None:
        path = Path.cwd() / ".jes" / "state" / "engineering_state.json"
        path.parent.mkdir(parents=True)
        path.write_text("{not json", encoding="utf-8")
        for argv in (
            ["state", "move", "--mode", "Plan", "--trigger", "evidence"],
            ["state", "show"],
            ["state", "validate"],
            ["state", "interpret", "--message", "Look around the module", "--mode", "Explore"],
        ):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(argv)
            self.assertEqual(rc, 2, argv)
            self.assertIn("ERROR", buf.getvalue())
            self.assertIn("not JSON", buf.getvalue())

        history = path.parent / "history.jsonl"
        history.write_text('{"wo_id":"WO-1"}\nthis is not json\n', encoding="utf-8")
        path.write_text("{}", encoding="utf-8")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["state", "show", "--history"])
        self.assertEqual(rc, 2)
        self.assertIn("history line 2", buf.getvalue())

    def test_failed_replace_does_not_append_history(self) -> None:
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                main(["state", "new", "--mode", "Explore", "--intent", "Start", "--scope", "docs"]),
                0,
            )
        state_path = Path.cwd() / ".jes" / "state" / "engineering_state.json"
        history = state_path.parent / "history.jsonl"
        before_state = state_path.read_text(encoding="utf-8")
        before_history = history.read_text(encoding="utf-8")
        with unittest.mock.patch("jes.state.os.replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                main(
                    [
                        "state",
                        "move",
                        "--mode",
                        "Model",
                        "--trigger",
                        "evidence",
                        "--reason",
                        "try",
                    ]
                )
        self.assertEqual(state_path.read_text(encoding="utf-8"), before_state)
        self.assertEqual(history.read_text(encoding="utf-8"), before_history)
        leftovers = list(state_path.parent.glob(".engineering_state.*.tmp"))
        self.assertEqual(leftovers, [])


if __name__ == "__main__":
    unittest.main()
