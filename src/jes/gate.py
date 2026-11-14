"""Authority gate commands: list and clear with audit history."""

from __future__ import annotations

from pathlib import Path

from jes.state import (
    StateFileError,
    append_history,
    detect_actor,
    exit_missing_state,
    exit_on_bad_file,
    gate_history_record,
    project_root,
    read_state,
    write_state,
)


def cmd_gate_list(path: Path, root: str | Path | None = None) -> int:
    if not path.is_file():
        return exit_missing_state(path)
    if path.parent.name == "archive":
        print("ERROR")
        print("- archived state is not live")
        return 2
    try:
        state = read_state(path)
    except StateFileError as exc:
        return exit_on_bad_file(exc)
    print("AUTHORITY_GATES")
    gates = state.get("authority_gates") or []
    if not gates:
        print("(none)")
        return 0
    for gate in gates:
        print(gate)
    return 0


def cmd_gate_clear(
    path: Path,
    gate: str,
    reason: str,
    root: str | Path | None = None,
) -> int:
    if not path.is_file():
        return exit_missing_state(path)
    if path.parent.name == "archive":
        print("ERROR")
        print("- archived state is not live")
        return 2
    text = reason.strip()
    if not text:
        print("ERROR")
        print("- --reason is required")
        return 2
    try:
        state = read_state(path)
    except StateFileError as exc:
        return exit_on_bad_file(exc)
    if state.get("status") == "empty" or "schema_version" not in state:
        print("NO_LIVE_STATE")
        return 2
    gates = list(state.get("authority_gates") or [])
    if gate not in gates:
        print("ERROR")
        print(f"- unknown authority gate: {gate}")
        return 2
    gates.remove(gate)
    state["authority_gates"] = gates
    from jes.check import validate_state

    errors = validate_state(state)
    if errors:
        print("REFUSED")
        for item in errors:
            print(f"- {item}")
        return 2
    write_state(state, path)
    project = project_root(path, root)
    append_history(
        path,
        gate_history_record(
            project,
            gate=gate,
            reason=text,
            actor=detect_actor(project),
        ),
        root=root,
    )
    print("GATE_CLEARED")
    print(f"gate: {gate}")
    remaining = state.get("authority_gates") or []
    print(f"authority_gates: {len(remaining)}")
    return 0