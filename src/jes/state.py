"""Portable Engineering State commands.

The project is the current directory, or ``--root``. The state file is
``.jes/state/<branch>.json`` there (git branch, or ``JES_BRANCH`` / ``--branch``),
or ``--state``. Legacy ``engineering_state.json`` is imported only via ``jes state migrate``.
This module does not use its own file path to find a repository.

The mode is always an argument. There is no English keyword list here.
Validation is ``jes.check.validate_state`` and the one schema next to that module.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from jes.branch import (
    ARCHIVE_DIR_NAME,
    LEGACY_HISTORY_NAME,
    LEGACY_STATE_NAME,
    archive_dir,
    branch_encode,
    detect_branch,
    exit_missing_state,
)
from jes.check import SCHEMA_PATH, check_path, validate_state

CHECKLIST = ["code", "tests", "docs", "contracts", "workflow"]


def _schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def mode_names() -> set[str]:
    return {item for item in _schema()["properties"]["current_mode"]["enum"] if item}


def trigger_names() -> set[str]:
    variants = _schema()["properties"]["movement_trigger"]["oneOf"]
    for variant in variants:
        if variant.get("type") == "object":
            return set(variant["properties"]["type"]["enum"])
    raise RuntimeError("movement_trigger enum missing from schema")


MODES = mode_names()
TRIGGER_TYPES = trigger_names()


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def utc_now_close_label() -> str:
    """UTC timestamp for close history and archive filenames (microsecond resolution)."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def resolve_state_path(
    state: str | None = None,
    root: str | None = None,
    branch: str | None = None,
) -> Path:
    """Canonical state file path for a project branch. Never derived from this package."""
    if state:
        return Path(state)
    base = Path(root) if root else Path.cwd()
    branch_key = detect_branch(base, branch)
    stem = branch_encode(branch_key)
    return base / ".jes" / "state" / f"{stem}.json"


def legacy_state_path(root: Path) -> Path:
    return root / ".jes" / "state" / LEGACY_STATE_NAME


def legacy_history_path(root: Path) -> Path:
    return root / ".jes" / "state" / LEGACY_HISTORY_NAME


def project_root(state_file: Path, root: str | Path | None = None) -> Path:
    """Directory that owns per-branch ``.jes/state/*.history.jsonl``.

    ``--root`` wins. Otherwise a file under ``<project>/.jes/state/`` names that project.
    Any other state path keeps history beside that file's parent so a caller cannot write
    into a different repository by accident.
    """
    if root:
        return Path(root)
    if state_file.parent.name == "state" and state_file.parent.parent.name == ".jes":
        return state_file.parent.parent.parent
    return state_file.parent


def history_path_for_state(state_file: Path) -> Path:
    """Append-only history beside the canonical per-branch state file."""
    stem = state_file.stem
    return state_file.parent / f"{stem}.history.jsonl"


def history_path(root: Path, branch: str | None = None, state_file: Path | None = None) -> Path:
    """History file for the resolved branch state (or explicit ``state_file``)."""
    if state_file is not None:
        return history_path_for_state(state_file)
    return history_path_for_state(resolve_state_path(root=str(root), branch=branch))


def empty_state() -> dict:
    return {
        "schema_version": "1.0",
        "cycle_intent": None,
        "scope": None,
        "execution_status": "idle",
        "current_mode": None,
        "movement_trigger": None,
        "relevant_workflow_phases": [],
        "applicable_rules": [],
        "required_artifacts": [],
        "open_questions": [],
        "active_operation": None,
        "authority_gates": [],
        "coherence_checklist": None,
        "updated_at": None,
    }


def normalize_movement_trigger(state: dict) -> dict:
    """Store movement_trigger.reason, the field named in docs/02.6.

    movement_trigger.note is a read alias for files written before that name.
    It is copied to reason when reason is absent, then dropped. Saves never write note.
    """
    trigger = state.get("movement_trigger")
    if not isinstance(trigger, dict) or "note" not in trigger:
        return state
    trigger = dict(trigger)
    note = trigger.pop("note")
    if "reason" not in trigger and isinstance(note, str) and note:
        trigger["reason"] = note
    state["movement_trigger"] = trigger
    return state


class StateFileError(Exception):
    """The state or history file cannot be read. Commands exit 2."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def is_archived_state_path(path: Path) -> bool:
    """True when ``path`` sits under ``.jes/state/archive/``."""
    for parent in path.parents:
        if parent.name == ARCHIVE_DIR_NAME and parent.parent.name == "state":
            return True
    return False


def refuse_archived_path(path: Path) -> int | None:
    if is_archived_state_path(path):
        print("ERROR")
        print("- archived state is not live")
        return 2
    return None


def read_state(path: Path) -> dict:
    if is_archived_state_path(path):
        raise StateFileError("archived state is not live")
    if not path.exists():
        return empty_state()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StateFileError(f"state file is not JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise StateFileError("state file must be a JSON object")
    if data.get("status") == "empty" or "schema_version" not in data:
        return empty_state()
    return normalize_movement_trigger(data)


def write_state(state: dict, path: Path) -> None:
    """Write the state by replacing a temp file in the same directory.

    Callers append history only after this returns, so a failed replace
    leaves the previous state and the previous history.
    """
    state = normalize_movement_trigger(dict(state))
    state["updated_at"] = utc_now()
    errors = validate_state(state)
    if errors:
        raise SystemExit("INVALID\n" + "\n".join(f"- {e}" for e in errors))
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".engineering_state.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def is_live(state: dict) -> bool:
    return state.get("execution_status") not in {None, "idle", "closed", "cancelled"} and bool(
        state.get("cycle_intent")
    )


def checklist_for(mode: str | None, status: str | None, current: object) -> object:
    if mode in {"Build", "Validate"} or status == "closed":
        if isinstance(current, list) and current:
            return current
        return list(CHECKLIST)
    return None


def initial_state(cycle_intent: str | None, scope: str | None, mode: str) -> dict:
    """A schema-valid state. ``mode`` is required and is not inferred from text.

    Invariant 3 (Engineer decision 2026-11-14, ``validation/FIELD_NOTES.md``):
    Build with open questions is stored as ``blocked``; no minimum-cycle field.
    """
    if mode not in MODES:
        raise SystemExit(f"invalid mode: {mode}")
    intent = cycle_intent.strip() if isinstance(cycle_intent, str) and cycle_intent.strip() else None
    questions: list[str] = []
    status = "idle"
    if intent:
        status = "interpreting"
        if not scope:
            questions = ["scope not yet bounded"]
        if mode == "Build" and questions:
            status = "blocked"
    return {
        "schema_version": "1.0",
        "cycle_intent": intent,
        "scope": scope,
        "execution_status": status,
        "current_mode": mode,
        "movement_trigger": None,
        "relevant_workflow_phases": [],
        "applicable_rules": [],
        "required_artifacts": [],
        "open_questions": questions,
        "active_operation": None,
        "authority_gates": [],
        "coherence_checklist": checklist_for(mode, status, None),
        "updated_at": utc_now(),
    }


def render_hud(state: dict) -> str:
    oq = state.get("open_questions") or []
    lines = [
        "────────────────────────────",
        "Cycle",
        str(state.get("cycle_intent") or "(none)"),
        "",
        "Mode",
        str(state.get("current_mode") or "(none)"),
        "",
        "Status",
        str(state.get("execution_status") or "(none)"),
        "",
        "Open Questions",
        str(len(oq)),
        "────────────────────────────",
    ]
    return "\n".join(lines)


def should_show_hud(state: dict, force: bool = False) -> bool:
    if force:
        return True
    return state.get("execution_status") in {"blocked", "awaiting_approval"}


def detect_actor(root: Path) -> str | None:
    for env_key in ("JES_ACTOR", "GIT_AUTHOR_NAME"):
        value = os.environ.get(env_key, "").strip()
        if value:
            return value
    try:
        result = subprocess.run(
            ["git", "config", "user.name"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if result.returncode == 0 and result.stdout.strip():
        return result.stdout.strip()
    return None


def git_head(root: Path) -> str | None:
    """Current commit of ``root``, or null when ``root`` is not a git checkout."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    sha = result.stdout.strip()
    return sha or None


def active_wo_id(root: Path, explicit: str | None = None) -> str | None:
    """The WO id the caller passed, or the single accepted order under ``.jes/bot/orders``.

    Zero or several accepted orders is not a guess: the pointer stays null.
    """
    if explicit:
        return explicit
    orders = root / ".jes" / "bot" / "orders"
    if not orders.is_dir():
        return None
    found: list[str] = []
    for path in sorted(orders.glob("*.md")):
        wid = None
        status = None
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("id:"):
                wid = line.split(":", 1)[1].strip()
            elif line.startswith("status:"):
                status = line.split(":", 1)[1].strip().split()[0]
        if status == "accepted" and wid:
            found.append(wid)
    if len(found) == 1:
        return found[0]
    return None


def history_record(
    root: Path,
    from_mode: str | None,
    to_mode: str | None,
    reason: str | None,
    wo: str | None = None,
    contract: str | None = None,
    report: str | None = None,
    tests: str | None = None,
    **extra: object,
) -> dict:
    """Pointers only. No document bodies, no diffs."""
    row = {
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "from_mode": from_mode,
        "to_mode": to_mode,
        "wo_id": active_wo_id(root, wo),
        "reason": reason,
        "git_commit": git_head(root),
        "artifacts": {
            "contract": contract,
            "report": report,
            "tests": tests,
        },
    }
    row.update(extra)
    return row


def gate_history_record(
    root: Path,
    gate: str,
    reason: str,
    actor: str | None = None,
) -> dict:
    return {
        "event": "gate_cleared",
        "timestamp": utc_now(),
        "gate": gate,
        "reason": reason,
        "actor": actor,
        "git_commit": git_head(root),
    }


def close_history_record(
    root: Path,
    branch: str,
    cycle_intent: str | None,
    close_reason: str,
    into_branch: str,
    closed_at: str,
) -> dict:
    return {
        "event": "cycle_closed",
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "branch": branch,
        "cycle_intent": cycle_intent,
        "closed_at": closed_at,
        "close_reason": close_reason,
        "into": into_branch,
        "git_commit": git_head(root),
    }


def branch_closed_notify_record(
    root: Path,
    source_branch: str,
    cycle_intent: str | None,
    close_reason: str,
    into_branch: str,
) -> dict:
    intent = cycle_intent or "(none)"
    summary = (
        f"Branch {source_branch!r} (intent: {intent}) was merged/closed into {into_branch!r}: "
        f"{close_reason}"
    )
    return {
        "event": "branch_closed",
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "branch": source_branch,
        "cycle_intent": cycle_intent,
        "close_reason": close_reason,
        "into": into_branch,
        "reason": summary,
        "git_commit": git_head(root),
    }


def rename_history_record(
    root: Path,
    old_branch: str,
    new_branch: str,
    actor: str | None = None,
) -> dict:
    return {
        "event": "branch_renamed",
        "timestamp": utc_now(),
        "old_branch": old_branch,
        "new_branch": new_branch,
        "actor": actor,
        "git_commit": git_head(root),
    }


class ArchiveStateError(Exception):
    """Archive move failed. Callers exit 2 and may roll back earlier steps."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def archive_timestamp_suffix(closed_at: str) -> str:
    """Compact UTC label for unique archive filenames (from ``utc_now()``)."""
    return closed_at.replace("-", "").replace(":", "").replace("T", "").rstrip("Z")


def archive_dest_paths(state_file: Path, root: Path, closed_at: str) -> tuple[Path, Path | None]:
    """Planned archive paths for a close at ``closed_at``."""
    destination_dir = archive_dir(root)
    stem = f"{state_file.stem}.{archive_timestamp_suffix(closed_at)}"
    dest_state = destination_dir / f"{stem}.json"
    history_file = history_path_for_state(state_file)
    dest_history = destination_dir / f"{stem}.history.jsonl" if history_file.is_file() else None
    return dest_state, dest_history


def truncate_history_lines(path: Path, keep_lines: int) -> None:
    """Truncate append-only history to the first ``keep_lines`` lines."""
    if keep_lines <= 0:
        if path.is_file():
            path.unlink()
        return
    if not path.is_file():
        return
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) <= keep_lines:
        return
    path.write_text("\n".join(lines[:keep_lines]) + "\n", encoding="utf-8")


def archive_branch_state(
    state_file: Path,
    root: Path,
    closed_at: str,
    dest_state: Path | None = None,
    dest_history: Path | None = None,
) -> tuple[Path, Path | None]:
    """Move live state and history into ``.jes/state/archive/`` with unique names."""
    if dest_state is None or dest_history is None:
        planned_state, planned_hist = archive_dest_paths(state_file, root, closed_at)
        dest_state = dest_state or planned_state
        dest_history = dest_history if dest_history is not None else planned_hist
    destination_dir = dest_state.parent
    destination_dir.mkdir(parents=True, exist_ok=True)
    if dest_state.exists():
        raise ArchiveStateError(f"archive destination already exists: {dest_state.name}")
    history_file = history_path_for_state(state_file)
    if history_file.is_file():
        if dest_history is None:
            raise ArchiveStateError("archive history destination missing")
        if dest_history.exists():
            raise ArchiveStateError(f"archive destination already exists: {dest_history.name}")
    try:
        os.replace(state_file, dest_state)
    except OSError as exc:
        raise ArchiveStateError(f"could not archive state: {exc}") from exc
    if history_file.is_file() and dest_history is not None:
        try:
            os.replace(history_file, dest_history)
        except OSError as exc:
            try:
                os.replace(dest_state, state_file)
            except OSError:
                pass
            raise ArchiveStateError(f"could not archive history: {exc}") from exc
        return dest_state, dest_history
    return dest_state, None


def append_history(canonical_state: Path, record: dict, root: str | Path | None = None) -> None:
    """Append one JSON line. Existing lines are never rewritten or deleted."""
    path = history_path_for_state(canonical_state)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_history(
    canonical_state: Path,
    wo: str | None = None,
    root: str | Path | None = None,
) -> list[dict]:
    path = history_path_for_state(canonical_state)
    if not path.is_file():
        return []
    rows: list[dict] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise StateFileError(f"history line {number} is not JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise StateFileError(f"history line {number} must be a JSON object")
        if wo is not None and row.get("wo_id") != wo:
            continue
        rows.append(row)
    return rows


def exit_on_bad_file(exc: StateFileError) -> int:
    print("ERROR")
    print(f"- {exc.message}")
    return 2


def cmd_migrate(path: Path, root: str | Path | None = None, force: bool = False) -> int:
    """Copy legacy single-file state and history into the current branch paths."""
    project = project_root(path, root)
    legacy = legacy_state_path(project)
    if not legacy.is_file():
        print("ERROR")
        print("- legacy state file not found")
        return 2
    if path.is_file() and not force:
        print("ERROR")
        print("- branch state file already exists (use --force to overwrite)")
        return 2
    try:
        data = read_state(legacy)
    except StateFileError as exc:
        return exit_on_bad_file(exc)
    write_state(data, path)
    hist_legacy = legacy_history_path(project)
    hist_branch = history_path_for_state(path)
    if hist_legacy.is_file():
        hist_branch.parent.mkdir(parents=True, exist_ok=True)
        if hist_branch.is_file() and not force:
            print("ERROR")
            print("- branch history file already exists (use --force to overwrite)")
            return 2
        hist_branch.write_text(hist_legacy.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"MIGRATED {legacy} -> {path}")
    if hist_legacy.is_file():
        print(f"MIGRATED {hist_legacy} -> {hist_branch}")
    return 0


def cmd_new(
    mode: str,
    path: Path,
    intent: str | None = None,
    scope: str | None = None,
    root: str | Path | None = None,
    wo: str | None = None,
    contract: str | None = None,
    report: str | None = None,
    tests: str | None = None,
) -> int:
    project = project_root(path, root)
    try:
        previous = read_state(path) if path.exists() else empty_state()
    except StateFileError as exc:
        return exit_on_bad_file(exc)
    if path.exists() and is_live(previous):
        print("ERROR")
        print("- a live cycle already exists")
        return 2
    state = initial_state(intent, scope, mode)
    errors = validate_state(state)
    if errors:
        print("INVALID")
        for item in errors:
            print(f"- {item}")
        return 1
    write_state(state, path)
    append_history(
        path,
        history_record(
            project,
            previous.get("current_mode"),
            mode,
            None,
            wo=wo,
            contract=contract,
            report=report,
            tests=tests,
        ),
        root=root,
    )
    print(f"CREATED {path}")
    # HUD stays hidden unless the new cycle is blocked or awaiting approval.
    # docs/02.6 and docs/08 do not define HUD visibility. integrations/cursor/RUNTIME.md does:
    # invisible by default, shown when blocked, awaiting approval, or the engineer asks.
    if should_show_hud(state):
        print(render_hud(state))
    return 0


def cmd_interpret(
    message: str,
    mode: str,
    path: Path,
    scope: str | None = None,
    persist: bool = True,
    force_hud: bool = False,
    root: str | Path | None = None,
) -> int:
    """Create or restore a cycle. ``mode`` is required. No keyword list."""
    if mode not in MODES:
        print("ERROR")
        print(f"- invalid mode: {mode}")
        return 2
    text = message.strip()
    try:
        existing = read_state(path) if path.exists() else empty_state()
    except StateFileError as exc:
        return exit_on_bad_file(exc)
    if path.exists() and is_live(existing) and existing.get("cycle_intent"):
        if existing["cycle_intent"].strip().lower() == text.lower():
            print("RESTORE")
            if should_show_hud(existing):
                print(render_hud(existing))
            else:
                print("hud: hidden")
            print(json.dumps(existing, indent=2, ensure_ascii=False))
            return 0
        print("CONFLICT")
        print("reason: live cycle exists with different cycle_intent")
        print(render_hud(existing))
        return 2

    state = initial_state(text, scope, mode)
    errors = validate_state(state)
    if errors:
        print("INVALID")
        for item in errors:
            print(f"- {item}")
        return 1
    if persist:
        write_state(state, path)
        print("CREATE_PERSISTED")
    else:
        print("CREATE_SESSION")
    if should_show_hud(state) or force_hud:
        print(render_hud(state))
    else:
        print("hud: hidden")
    print(json.dumps(state, indent=2, ensure_ascii=False))
    return 0


def cmd_close(
    path: Path,
    close_reason: str,
    into: str = "main",
    root: str | Path | None = None,
    branch: str | None = None,
) -> int:
    """Close the current branch cycle, notify ``into``, and archive live files."""
    refused = refuse_archived_path(path)
    if refused is not None:
        return refused
    text = close_reason.strip()
    if not text:
        print("ERROR")
        print("- --reason is required")
        return 2
    project = project_root(path, root)
    current_branch = detect_branch(project, branch)
    if current_branch == "main":
        print("ERROR")
        print("- refusing close on branch main")
        return 2
    if not path.is_file():
        return exit_missing_state(path)
    target_path = resolve_state_path(root=str(project), branch=into)
    if not target_path.is_file():
        print("ERROR")
        print(f"- target branch state not found: {target_path}")
        return 2
    try:
        live_state = read_state(path)
    except StateFileError as exc:
        return exit_on_bad_file(exc)
    if live_state.get("status") == "empty" or "schema_version" not in live_state:
        print("NO_LIVE_STATE")
        return 2

    closed_snapshot = normalize_movement_trigger(dict(live_state))
    closed_snapshot["execution_status"] = "closed"
    closed_snapshot["active_operation"] = None
    mode = closed_snapshot.get("current_mode")
    status = closed_snapshot.get("execution_status")
    current_chk = closed_snapshot.get("coherence_checklist")
    closed_snapshot["coherence_checklist"] = checklist_for(mode, status, current_chk)
    errors = validate_state(closed_snapshot)
    if errors:
        print("REFUSED")
        for item in errors:
            print(f"- {item}")
        return 2

    closed_at = utc_now_close_label()
    dest_state, dest_history = archive_dest_paths(path, project, closed_at)
    if dest_state.exists():
        print("ERROR")
        print(f"- archive destination already exists: {dest_state.name}")
        return 2
    if dest_history is not None and dest_history.exists():
        print("ERROR")
        print(f"- archive destination already exists: {dest_history.name}")
        return 2

    intent = closed_snapshot.get("cycle_intent")
    source_history = history_path_for_state(path)
    target_history = history_path_for_state(target_path)
    source_hist_lines = (
        len(source_history.read_text(encoding="utf-8").splitlines()) if source_history.is_file() else 0
    )
    target_hist_lines = (
        len(target_history.read_text(encoding="utf-8").splitlines()) if target_history.is_file() else 0
    )

    try:
        write_state(closed_snapshot, path)
        append_history(
            path,
            close_history_record(
                project,
                current_branch,
                intent if isinstance(intent, str) else None,
                text,
                into,
                closed_at,
            ),
            root=root,
        )
        append_history(
            target_path,
            branch_closed_notify_record(
                project,
                current_branch,
                intent if isinstance(intent, str) else None,
                text,
                into,
            ),
            root=root,
        )
        archived_state, archived_hist = archive_branch_state(
            path,
            project,
            closed_at,
            dest_state=dest_state,
            dest_history=dest_history,
        )
    except ArchiveStateError as exc:
        write_state(live_state, path)
        truncate_history_lines(source_history, source_hist_lines)
        truncate_history_lines(target_history, target_hist_lines)
        print("ERROR")
        print(f"- {exc.message}")
        return 2

    print("CLOSED")
    print(f"branch: {current_branch}")
    print(f"into: {into}")
    print(f"archived_state: {archived_state}")
    if archived_hist is not None:
        print(f"archived_history: {archived_hist}")
    return 0


def cmd_rename(
    old_branch: str,
    new_branch: str,
    root: str | Path | None = None,
) -> int:
    """Rename per-branch state files atomically."""
    if not old_branch.strip() or not new_branch.strip():
        print("ERROR")
        print("- old and new branch names are required")
        return 2
    project = Path(root) if root else Path.cwd()
    old_path = resolve_state_path(root=str(project), branch=old_branch)
    new_path = resolve_state_path(root=str(project), branch=new_branch)
    if not old_path.is_file():
        print("ERROR")
        print(f"- source state not found: {old_path}")
        return 2
    if new_path.is_file():
        print("ERROR")
        print("- target state already exists")
        return 2
    old_history = history_path_for_state(old_path)
    new_history = history_path_for_state(new_path)
    if new_history.is_file():
        print("ERROR")
        print("- target history already exists")
        return 2
    new_path.parent.mkdir(parents=True, exist_ok=True)
    os.replace(old_path, new_path)
    if old_history.is_file():
        os.replace(old_history, new_history)
    append_history(
        new_path,
        rename_history_record(
            project,
            old_branch,
            new_branch,
            actor=detect_actor(project),
        ),
        root=root,
    )
    print("RENAMED")
    print(f"from: {old_branch}")
    print(f"to: {new_branch}")
    print(f"state: {new_path}")
    return 0


def cmd_move(
    path: Path,
    mode: str,
    trigger: str,
    reason: str | None = None,
    intent: str | None = None,
    root: str | Path | None = None,
    wo: str | None = None,
    contract: str | None = None,
    report: str | None = None,
    tests: str | None = None,
) -> int:
    refused = refuse_archived_path(path)
    if refused is not None:
        return refused
    """Same transition checks as the reference ``cmd_move``, including invariant 5.

    ``reason`` is stored in ``movement_trigger.reason``. A legacy ``note`` on
    disk is a read alias and is not written back.
    """
    if not path.is_file():
        return exit_missing_state(path)
    try:
        state = read_state(path)
    except StateFileError as exc:
        return exit_on_bad_file(exc)
    if state.get("status") == "empty" or "schema_version" not in state:
        print("NO_LIVE_STATE")
        return 2
    # Invariant 5: a move requires a typed trigger.
    if trigger not in TRIGGER_TYPES:
        print(f"INVALID_TRIGGER: {trigger}")
        return 1
    if mode not in MODES:
        print(f"invalid mode: {mode}")
        return 1
    if state.get("authority_gates"):
        print("REFUSED: authority_gates pending")
        return 2

    state["current_mode"] = mode
    stored = {"type": trigger}
    if reason:
        stored["reason"] = reason
    state["movement_trigger"] = stored
    if intent:
        state["cycle_intent"] = intent.strip()
    # Same checklist rule as the reference cmd_move: present on Build and Validate, else null.
    # validate_state then refuses a result that breaks invariant 8, including a closed cycle.
    if mode in {"Build", "Validate"}:
        current = state.get("coherence_checklist")
        state["coherence_checklist"] = current if isinstance(current, list) and current else list(CHECKLIST)
    else:
        state["coherence_checklist"] = None
    if state.get("execution_status") == "interpreting":
        state["execution_status"] = "active"
    errors = validate_state(state)
    if errors:
        print("REFUSED")
        for item in errors:
            print(f"- {item}")
        return 2
    from_mode = read_state(path).get("current_mode")
    write_state(state, path)
    project = project_root(path, root)
    append_history(
        path,
        history_record(
            project,
            from_mode,
            mode,
            reason,
            wo=wo,
            contract=contract,
            report=report,
            tests=tests,
        ),
        root=root,
    )
    print("MOVED")
    print(f"current_mode: {state['current_mode']}")
    print(f"movement_trigger: {state['movement_trigger']}")
    print(json.dumps(state, indent=2, ensure_ascii=False))
    return 0


def cmd_show(
    path: Path,
    force_hud: bool = True,
    history: bool = False,
    wo: str | None = None,
    root: str | Path | None = None,
) -> int:
    if not history:
        refused = refuse_archived_path(path)
        if refused is not None:
            return refused
    if history:
        try:
            rows = read_history(path, wo, root=root)
        except StateFileError as exc:
            return exit_on_bad_file(exc)
        print("HISTORY")
        if not rows:
            print("(none)")
            return 0
        for row in rows:
            print(json.dumps(row, ensure_ascii=False))
        return 0
    if not path.is_file():
        return exit_missing_state(path)
    try:
        state = read_state(path)
    except StateFileError as exc:
        return exit_on_bad_file(exc)
    if should_show_hud(state, force=force_hud):
        print(render_hud(state))
    print(json.dumps(state, indent=2, ensure_ascii=False))
    return 0


def cmd_validate(path: Path, root: str | Path | None = None) -> int:
    """Same function as ``jes check``."""
    return check_path(path, root=root)
