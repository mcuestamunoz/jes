"""movement_trigger stores reason, as in docs/02.6_ENGINEERING_STATE.md.

note is only a read alias. state_tool.validate_state is jes.check.validate_state.
The schema file is src/jes/engineering_state.schema.json. cmd_validate checks
the file on disk and does not rewrite it.
"""

from __future__ import annotations

import argparse
import importlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import jsonschema

import state_tool

SCHEMA = json.loads(state_tool.SCHEMA_PATH.read_text(encoding="utf-8"))
VALIDATOR = jsonschema.Draft202012Validator(
    SCHEMA, format_checker=jsonschema.FormatChecker()
)

WRITERS = ("analyze", "explain", "implement", "plan", "research", "review")


def schema_errors(document: dict) -> list[str]:
    return sorted(err.message for err in VALIDATOR.iter_errors(document))


def base_state() -> dict:
    return {
        "schema_version": "1.0",
        "cycle_intent": "Implement feature X",
        "scope": "feature X only",
        "execution_status": "active",
        "current_mode": "Plan",
        "movement_trigger": None,
        "relevant_workflow_phases": ["Plan"],
        "applicable_rules": [],
        "required_artifacts": [],
        "open_questions": [],
        "active_operation": None,
        "authority_gates": [],
        "coherence_checklist": None,
        "updated_at": "2026-08-05T17:18:16Z",
    }


class MovementTriggerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._orig = state_tool.STATE_PATH
        self.tmp = tempfile.TemporaryDirectory()
        state_tool.STATE_PATH = Path(self.tmp.name) / "engineering_state.json"

    def tearDown(self) -> None:
        state_tool.STATE_PATH = self._orig
        self.tmp.cleanup()

    def test_move_writes_reason_and_matches_schema(self) -> None:
        state_tool.STATE_PATH.write_text(json.dumps(base_state()), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            rc = state_tool.cmd_move(
                argparse.Namespace(
                    mode="Build",
                    trigger="objective",
                    reason="Engineer requested Implement",
                    intent=None,
                )
            )
        self.assertEqual(rc, 0)
        saved = json.loads(state_tool.STATE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            saved["movement_trigger"],
            {"type": "objective", "reason": "Engineer requested Implement"},
        )
        self.assertEqual(schema_errors(saved), [])

    def test_move_omits_reason_when_absent(self) -> None:
        state_tool.STATE_PATH.write_text(json.dumps(base_state()), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            rc = state_tool.cmd_move(
                argparse.Namespace(
                    mode="Validate",
                    trigger="evidence",
                    reason=None,
                    intent=None,
                )
            )
        self.assertEqual(rc, 0)
        saved = json.loads(state_tool.STATE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(saved["movement_trigger"], {"type": "evidence"})
        self.assertEqual(schema_errors(saved), [])

    def test_load_legacy_note_as_reason_without_rewriting_disk(self) -> None:
        legacy = base_state()
        legacy["movement_trigger"] = {"type": "objective", "note": "legacy text"}
        state_tool.STATE_PATH.write_text(json.dumps(legacy), encoding="utf-8")
        self.assertNotEqual(schema_errors(legacy), [])

        loaded = state_tool.load_state()
        self.assertEqual(
            loaded["movement_trigger"],
            {"type": "objective", "reason": "legacy text"},
        )
        self.assertEqual(schema_errors(loaded), [])
        self.assertEqual(state_tool.validate_state(loaded), [])

        disk = json.loads(state_tool.STATE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(disk["movement_trigger"]["note"], "legacy text")

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = state_tool.cmd_validate(argparse.Namespace(file=str(state_tool.STATE_PATH)))
        self.assertEqual(rc, 1)
        self.assertIn("INVALID", buf.getvalue())
        self.assertNotIn("\nVALID", buf.getvalue())
        disk_after = json.loads(state_tool.STATE_PATH.read_text(encoding="utf-8"))
        self.assertIn("note", disk_after["movement_trigger"])

    def test_reason_kept_when_note_also_present(self) -> None:
        state = base_state()
        state["movement_trigger"] = {"type": "decision", "reason": "kept", "note": "dropped"}
        normalized = state_tool.normalize_movement_trigger(state)
        self.assertEqual(normalized["movement_trigger"], {"type": "decision", "reason": "kept"})
        self.assertEqual(schema_errors(normalized), [])

    def test_note_flag_stores_reason(self) -> None:
        args = state_tool.build_parser().parse_args(
            ["move", "--mode", "Validate", "--trigger", "evidence", "--note", "from old flag"]
        )
        self.assertEqual(args.reason, "from old flag")
        state_tool.STATE_PATH.write_text(json.dumps(base_state()), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            rc = state_tool.cmd_move(args)
        self.assertEqual(rc, 0)
        saved = json.loads(state_tool.STATE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(saved["movement_trigger"]["reason"], "from old flag")
        self.assertNotIn("note", saved["movement_trigger"])
        self.assertEqual(schema_errors(saved), [])

    def test_operation_saves_write_reason(self) -> None:
        legacy = base_state()
        legacy["movement_trigger"] = {"type": "objective", "note": "round trip"}
        for name in WRITERS:
            module = importlib.import_module(name)
            original = module.STATE_PATH
            target = Path(self.tmp.name) / f"{name}.json"
            module.STATE_PATH = target
            try:
                module.save_state(legacy)
            finally:
                module.STATE_PATH = original
            saved = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(
                saved["movement_trigger"],
                {"type": "objective", "reason": "round trip"},
                name,
            )
            self.assertEqual(schema_errors(saved), [], name)

    def test_invariant_3_move_refuses_build_while_questions_remain(self) -> None:
        document = base_state()
        document["open_questions"] = ["which API"]
        state_tool.STATE_PATH.write_text(json.dumps(document), encoding="utf-8")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = state_tool.cmd_move(
                argparse.Namespace(
                    mode="Build",
                    trigger="objective",
                    reason="try Build",
                    intent=None,
                )
            )
        self.assertEqual(rc, 2)
        self.assertIn("invariant 3:", buf.getvalue())
        saved = json.loads(state_tool.STATE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(saved["current_mode"], "Plan")


class SchemaValidatorTests(unittest.TestCase):
    def test_validate_accepts_a_schema_document(self) -> None:
        buf = io.StringIO()
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(base_state(), handle)
            path = handle.name
        try:
            with redirect_stdout(buf):
                rc = state_tool.cmd_validate(argparse.Namespace(file=path))
        finally:
            Path(path).unlink()
        self.assertEqual(rc, 0)
        self.assertIn("VALID", buf.getvalue())

    def test_validate_rejects_unknown_active_operation(self) -> None:
        state = base_state()
        state["active_operation"] = "implementation"
        self.assertNotEqual(state_tool.validate_state(state), [])
        self.assertNotEqual(schema_errors(state), [])

    def test_validate_rejects_fields_outside_the_schema(self) -> None:
        state = base_state()
        state["closed_this_turn"] = True
        errors = state_tool.validate_state(state)
        self.assertNotEqual(errors, [])
        self.assertEqual(errors, [f"schema: {item}" for item in schema_errors(state)])

    def test_validate_rejects_a_bad_timestamp(self) -> None:
        state = base_state()
        state["updated_at"] = "not-a-date"
        self.assertNotEqual(state_tool.validate_state(state), [])

    def test_validate_state_is_the_package_function(self) -> None:
        import jes.check as check

        self.assertIs(state_tool.validate_state, check.validate_state)
        self.assertEqual(state_tool.SCHEMA_PATH.resolve(), check.SCHEMA_PATH.resolve())

    def test_code_enums_match_the_schema(self) -> None:
        mode_enum = {item for item in SCHEMA["properties"]["current_mode"]["enum"] if item}
        self.assertEqual(state_tool.MODES, mode_enum)
        trigger = next(
            variant
            for variant in SCHEMA["properties"]["movement_trigger"]["oneOf"]
            if variant.get("type") == "object"
        )
        self.assertEqual(state_tool.TRIGGER_TYPES, set(trigger["properties"]["type"]["enum"]))
        operations = {
            item for item in SCHEMA["properties"]["active_operation"]["enum"] if item
        }
        self.assertEqual(
            operations,
            {
                "Research",
                "Analyze",
                "Plan",
                "Implement",
                "Review",
                "Validate",
                "Document",
                "Explain",
                "Refactor",
            },
        )

    def test_active_operation_enum_matches_operation_headings(self) -> None:
        doc = (state_tool.ROOT / "docs" / "08_ENGINEERING_OPERATIONS.md").read_text(encoding="utf-8")
        headings: list[str] = []
        in_definitions = False
        for line in doc.splitlines():
            if line.startswith("## Operation definitions"):
                in_definitions = True
                continue
            if in_definitions and line.startswith("## "):
                break
            if in_definitions and line.startswith("### "):
                headings.append(line[4:].strip())
        enum = [item for item in SCHEMA["properties"]["active_operation"]["enum"] if item]
        self.assertEqual(enum, headings)


if __name__ == "__main__":
    unittest.main()
