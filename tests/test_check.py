"""Invariant checks for jes.check.validate_state.

Numbers are the list in docs/02.6_ENGINEERING_STATE.md.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from jes.check import SCHEMA_PATH, check_path, validate_state
from jes.cli import main


def state(**overrides: object) -> dict:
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
        "open_questions": [],
        "active_operation": None,
        "authority_gates": [],
        "coherence_checklist": None,
        "updated_at": "2026-08-05T17:18:16Z",
    }
    document.update(overrides)
    return document


class InvariantTests(unittest.TestCase):
    def test_invariant_1_rejects_a_second_mode_field(self) -> None:
        document = state()
        document["current_modes"] = ["Plan", "Build"]
        errors = validate_state(document)
        self.assertTrue(any(item.startswith("schema:") for item in errors))

    def test_invariant_2_mode_must_match_the_operation(self) -> None:
        errors = validate_state(state(current_mode="Build", active_operation="Research"))
        self.assertIn(
            "invariant 2: current_mode 'Build' is not coherent with active_operation 'Research'",
            errors,
        )

    def test_invariant_2_research_in_model_is_coherent(self) -> None:
        self.assertEqual(
            validate_state(state(current_mode="Model", active_operation="Research")),
            [],
        )

    def test_invariant_2_does_not_invent_a_pair_for_document(self) -> None:
        errors = validate_state(state(current_mode="Explore", active_operation="Document"))
        self.assertFalse(any(item.startswith("invariant 2:") for item in errors))

    def test_invariant_3_build_with_questions_must_be_blocked(self) -> None:
        errors = validate_state(
            state(
                current_mode="Build",
                execution_status="active",
                open_questions=["which API"],
                coherence_checklist=["code", "tests"],
            )
        )
        self.assertTrue(any(item.startswith("invariant 3:") for item in errors))

    def test_invariant_3_blocked_build_with_questions_is_allowed(self) -> None:
        self.assertEqual(
            validate_state(
                state(
                    current_mode="Build",
                    execution_status="blocked",
                    open_questions=["which API"],
                    coherence_checklist=["code", "tests"],
                )
            ),
            [],
        )

    def test_invariant_6_governance_is_not_a_mode(self) -> None:
        errors = validate_state(state(current_mode="Governance"))
        self.assertTrue(any(item.startswith("schema:") for item in errors))

    def test_invariant_7_active_without_intent_or_mode(self) -> None:
        no_intent = validate_state(state(cycle_intent=None, execution_status="active"))
        self.assertTrue(any(item.startswith("invariant 7:") and "cycle_intent" in item for item in no_intent))
        no_mode = validate_state(state(current_mode=None, execution_status="active"))
        self.assertTrue(any("current_mode" in item for item in no_mode))

    def test_invariant_7_closed_operation_is_contradictory(self) -> None:
        errors = validate_state(
            state(
                execution_status="closed",
                current_mode="Validate",
                active_operation="Review",
                coherence_checklist=["docs"],
            )
        )
        self.assertTrue(any("active_operation must be null" in item for item in errors))

    def test_invariant_8_checklist_follows_build_validate_and_closed(self) -> None:
        missing = validate_state(state(current_mode="Build", coherence_checklist=None))
        self.assertTrue(any(item.startswith("invariant 8:") for item in missing))
        early = validate_state(state(current_mode="Explore", coherence_checklist=["docs"]))
        self.assertTrue(any("must be null" in item for item in early))
        closed = validate_state(
            state(execution_status="closed", current_mode="Explore", coherence_checklist=["docs"])
        )
        self.assertFalse(any(item.startswith("invariant 8:") for item in closed))

    def test_invariant_9_closed_with_pending_gates(self) -> None:
        errors = validate_state(
            state(
                execution_status="closed",
                current_mode="Validate",
                authority_gates=["Engineer merge"],
                coherence_checklist=["docs"],
            )
        )
        self.assertTrue(any(item.startswith("invariant 9:") for item in errors))

    def test_invariant_10_rejects_extra_keys(self) -> None:
        document = state()
        document["mode_intention"] = "copied from cognition"
        errors = validate_state(document)
        self.assertTrue(any(item.startswith("schema:") for item in errors))

    def test_invariants_4_and_5_are_not_invented_on_a_snapshot(self) -> None:
        # Invariant 4 is who closed Decide. Invariant 5 is the move action.
        # A Plan snapshot with a null trigger is still the initial state.
        self.assertEqual(validate_state(state(movement_trigger=None, current_mode="Plan")), [])
        source = Path(__file__).resolve().parents[1].joinpath("src/jes/check.py").read_text(encoding="utf-8")
        self.assertIn("Invariant 4", source)
        self.assertIn("Invariant 5", source)

    def test_schema_loads_from_package_data_and_repo_has_one_copy(self) -> None:
        from importlib.resources import files

        packaged = json.loads(
            files("jes").joinpath("engineering_state.schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual(packaged["$id"], "jes-engineering-state-v1")
        self.assertEqual(json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))["$id"], packaged["$id"])
        repo = None
        for parent in Path(__file__).resolve().parents:
            if (parent / "pyproject.toml").is_file() and (parent / "src" / "jes").is_dir():
                repo = parent
                break
        if repo is None:
            self.skipTest("repository tree is not beside this test")
        skip = {".git", "build", "dist", ".venv"}
        found = [
            path
            for path in repo.rglob("engineering_state.schema.json")
            if not any(part in skip or part.endswith(".egg-info") for part in path.parts)
        ]
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].name == "engineering_state.schema.json")


class CheckCommandTests(unittest.TestCase):
    def test_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "good.json"
            bad = root / "bad.json"
            good.write_text(json.dumps(state()), encoding="utf-8")
            broken = state(current_mode="Build", active_operation="Research")
            bad.write_text(json.dumps(broken), encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(check_path(good), 0)
            self.assertIn("VALID", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(check_path(bad), 1)
            self.assertIn("INVALID", buf.getvalue())
            self.assertIn("invariant 2:", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["check", "--state", str(root / "missing.json")]), 2)
            self.assertIn("ERROR", buf.getvalue())
            self.assertIn("state file not found", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
