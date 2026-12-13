"""The only Engineering State validator.

The schema file next to this module is the only copy.
``validate_state`` is the only check. ``state_tool.validate_state`` is this function.

Invariant numbers are the numbered list in ``docs/02.6_ENGINEERING_STATE.md``.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

SCHEMA_PATH = Path(__file__).resolve().with_name("engineering_state.schema.json")

# Invariant 2 pairs this repository already treats as coherent
# (integrations/cursor/runtime/operation_selection.py used to own this table).
# docs/02.6 does not list the pairs. Validate, Document, and Refactor are
# absent on purpose: Document is not a mode (docs/02.5), and no finished
# coherence rule for Refactor or the Validate operation is stated in 02.6.
MODE_COMPAT: dict[str, frozenset[str]] = {
    "Research": frozenset({"Explore", "Model"}),
    "Review": frozenset({"Validate"}),
    "Explain": frozenset({"Explore"}),
    "Analyze": frozenset({"Model"}),
    "Plan": frozenset({"Plan"}),
    "Implement": frozenset({"Build"}),
}


def schema_errors(state: object) -> list[str]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(
        schema, format_checker=jsonschema.FormatChecker()
    )
    return sorted(err.message for err in validator.iter_errors(state))


def invariant_errors(state: dict) -> list[str]:
    """Yes/no checks from docs/02.6. Each message names the invariant number.

    Not decided here, and not invented:
    - Invariant 1 is the schema's single ``current_mode`` field.
    - Invariant 4 (who closed Decide) is not stored in the state.
    - Invariant 5 is a rule about the movement action. A stored null trigger
      is the initial state in docs/02.7. ``jes state move`` requires a typed trigger.
    - Invariant 6 (Governance is not a mode) is the schema mode enum.
    - Invariant 3: Engineer decision 2026-11-14 (``validation/FIELD_NOTES.md``,
      item 6). Strict blocking only — no field for a minimum-cycle acceptance.
      Core 02.6 prose is unchanged; this checker enforces the blocking half.
    - Invariant 9 does not check that ``required_artifacts`` text is satisfied.
      It only rejects ``closed`` while ``authority_gates`` is non-empty.
    - Invariant 10's extra keys are rejected by the schema. Whether a string
      repeats a sentence from docs/02.5 is not decidable from the file.
    """
    errors: list[str] = []
    mode = state.get("current_mode")
    status = state.get("execution_status")
    operation = state.get("active_operation")
    questions = state.get("open_questions") or []
    gates = state.get("authority_gates") or []
    checklist = state.get("coherence_checklist")
    intent = state.get("cycle_intent")

    # Invariant 2.
    if operation in MODE_COMPAT and mode not in MODE_COMPAT[operation]:
        errors.append(
            "invariant 2: current_mode "
            f"{mode!r} is not coherent with active_operation {operation!r}"
        )

    # Invariant 3. Build with remaining questions is blocked, not active.
    if mode == "Build" and questions and status != "blocked":
        errors.append(
            "invariant 3: Build must be blocked while open_questions remain"
        )

    # Invariant 7. Incomplete or contradictory snapshots must be blocked.
    live_with_intent = {"interpreting", "active", "awaiting_approval"}
    if status in live_with_intent and (not isinstance(intent, str) or not intent.strip()):
        errors.append(
            "invariant 7: a live cycle with no cycle_intent is incomplete and must be blocked"
        )
    if status in {"interpreting", "active"} and mode is None:
        errors.append(
            "invariant 7: a live cycle with no current_mode is incomplete and must be blocked"
        )
    if status in {"idle", "closed", "cancelled"} and operation is not None:
        errors.append(
            "invariant 7: active_operation must be null when execution_status "
            "is idle, closed, or cancelled"
        )

    # Invariant 8. Present for Build, Validate, and a closed cycle; null otherwise.
    close_context = mode in {"Build", "Validate"} or status == "closed"
    if close_context:
        if not isinstance(checklist, list) or len(checklist) == 0:
            errors.append(
                "invariant 8: coherence_checklist must be present for Build, Validate, or closed"
            )
    elif checklist is not None:
        errors.append(
            "invariant 8: coherence_checklist must be null outside Build, Validate, and closed"
        )

    # Invariant 9.
    if status == "closed" and gates:
        errors.append(
            "invariant 9: closed is not allowed while authority_gates are pending"
        )

    return errors


def validate_state(state: dict) -> list[str]:
    """Schema first, then the invariant checks. One function, one schema."""
    found = schema_errors(state)
    if found:
        return [f"schema: {item}" for item in found]
    return invariant_errors(state)


def orphan_state_warnings(project_root: Path) -> list[str]:
    """Warn when a live state file has no matching local or remote git branch."""
    from jes.branch import (
        branch_decode,
        branch_exists_in_git,
        is_git_work_tree,
        live_state_json_files,
    )

    if not is_git_work_tree(project_root):
        return []
    warnings: list[str] = []
    for state_path in live_state_json_files(project_root):
        branch = branch_decode(state_path.stem)
        if branch in {"default", "main"}:
            if branch == "main" and branch_exists_in_git(project_root, "main"):
                continue
            if branch == "default":
                continue
        if branch.startswith("detached-"):
            continue
        if branch_exists_in_git(project_root, branch):
            continue
        warnings.append(
            "WARNING: orphan state file "
            f"{state_path.name} — git branch {branch!r} not found locally or on origin"
        )
    return warnings


def check_path(path: Path, root: Path | str | None = None, strict: bool = False) -> int:
    """Return 0 valid, 1 invalid, 2 missing file or unreadable JSON."""
    from jes.branch import exit_missing_state
    from jes.state import project_root

    if root:
        project = Path(root)
    elif path.is_file():
        project = project_root(path, None)
    else:
        project = Path.cwd()
    orphan_lines = orphan_state_warnings(project)

    from jes.policy import policy_problems, state_optional

    if not path.is_file():
        if state_optional(project):
            return _report_policy(policy_problems(project, path, strict=strict), orphan_lines)
        for line in orphan_lines:
            print(line)
        return exit_missing_state(path)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print("ERROR")
        print(f"- state file is not JSON: {exc.msg}")
        return 2
    if not isinstance(document, dict):
        print("ERROR")
        print("- state file must be a JSON object")
        return 2
    errors = validate_state(document)
    if errors:
        print("INVALID")
        for item in errors:
            print(f"- {item}")
        for line in orphan_lines:
            print(line)
        return 1
    from jes.evidence import evidence_problems

    stale = evidence_problems(project, path)
    if stale:
        print("STALE")
        for item in stale:
            print(f"- {item}")
        for line in orphan_lines:
            print(line)
        return 1
    violations = policy_problems(project, path, strict=strict)
    return _report_policy(violations, orphan_lines)


def _report_policy(violations: list[str], orphan_lines: list[str]) -> int:
    if violations:
        print("POLICY")
        for item in violations:
            print(f"- {item}")
        for line in orphan_lines:
            print(line)
        return 1
    print("VALID")
    for line in orphan_lines:
        print(line)
    return 0
