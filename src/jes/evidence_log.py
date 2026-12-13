"""Mechanical evidence: ``jes run`` records what a command really did.

Each run appends one ``mechanical_evidence`` line to the branch history
(``.jes/state/<branch>.history.jsonl``). Existing readers ignore the extra
``kind`` field, so the JSONL format stays backward compatible.

``jes check`` later uses these lines to prove that every policy
``required_commands`` entry passed on a clean tree at the current ``HEAD``.
"""

from __future__ import annotations

import hashlib
import json
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from jes.state import append_history, history_path_for_state, project_root

KIND = "mechanical_evidence"
STATE_DIR_PREFIX = ".jes/state/"
EXIT_NOT_FOUND = 127
EXIT_NOT_EXECUTABLE = 126


def _git(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=project, capture_output=True, text=True, check=False)


def git_head(project: Path) -> str | None:
    result = _git(project, "rev-parse", "HEAD")
    sha = result.stdout.strip()
    return sha if result.returncode == 0 and sha else None


def is_dirty(project: Path) -> bool | None:
    """True when ``git status --porcelain`` lists changes outside ``.jes/``.

    ``.jes/`` is excluded because ``jes run`` itself writes history there;
    counting it would make every second run dirty. None when git cannot say.
    """
    result = _git(project, "status", "--porcelain", "--", ".", ":(exclude).jes")
    if result.returncode != 0:
        return None
    return bool(result.stdout.strip())


def normalize_command(command: str | list[str]) -> str:
    """Canonical text for a command so a rule and a record compare equal."""
    argv = shlex.split(command) if isinstance(command, str) else list(command)
    return shlex.join(argv)


def execute(argv: list[str], cwd: Path) -> tuple[int, bytes, bytes]:
    """Run ``argv`` without a shell. Returns (exit code, stdout, stderr)."""
    try:
        proc = subprocess.run(argv, cwd=cwd, capture_output=True, check=False)
    except FileNotFoundError:
        return EXIT_NOT_FOUND, b"", f"jes run: command not found: {argv[0]}\n".encode()
    except PermissionError:
        return EXIT_NOT_EXECUTABLE, b"", f"jes run: not executable: {argv[0]}\n".encode()
    code = proc.returncode
    if code < 0:
        code = 128 - code
    return code, proc.stdout, proc.stderr


def _emit(stream, data: bytes) -> None:
    stream.flush()
    raw = getattr(stream, "buffer", None)
    if raw is not None:
        raw.write(data)
        raw.flush()
    else:
        stream.write(data.decode(errors="replace"))


def cmd_run(argv: list[str], state_file: Path, root: str | Path | None = None) -> int:
    if argv and argv[0] == "--":
        argv = argv[1:]
    if not argv:
        print("ERROR")
        print("- usage: jes run -- <command> [args...]")
        return 2
    project = project_root(state_file, root)
    commit = git_head(project)
    dirty = is_dirty(project)
    code, out, err = execute(argv, project)
    _emit(sys.stdout, out)
    _emit(sys.stderr, err)
    record = {
        "kind": KIND,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": shlex.join(argv),
        "exit_code": code,
        "output_sha256": hashlib.sha256(out + err).hexdigest(),
        "git_commit": commit,
        "dirty": dirty,
    }
    try:
        append_history(state_file, record, root)
    except OSError as exc:
        print("ERROR")
        print(f"- could not record evidence: {exc}")
        return 2
    return code


def read_records(state_file: Path) -> list[dict]:
    """Mechanical evidence lines in file order. Unreadable lines are skipped."""
    path = history_path_for_state(state_file)
    if not path.is_file():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and row.get("kind") == KIND:
            rows.append(row)
    return rows


def _only_state_changes(project: Path, old: str, new: str) -> bool:
    """True when commits old..new touch nothing outside ``.jes/state/``."""
    result = _git(project, "diff", "--name-only", f"{old}..{new}")
    if result.returncode != 0:
        return False
    return all(n.startswith(STATE_DIR_PREFIX) for n in result.stdout.splitlines() if n)


def command_problems(project: Path, state_file: Path, commands: list[str]) -> list[str]:
    """One line per required command that lacks passing evidence at ``HEAD``."""
    head = git_head(project)
    records = read_records(state_file)
    problems: list[str] = []
    for command in commands:
        wanted = normalize_command(command)
        mine = [r for r in records if r.get("command") == wanted]
        if not mine:
            problems.append(f"required_commands: no `jes run` evidence for `{wanted}`")
            continue
        last = mine[-1]
        if last.get("exit_code") != 0:
            problems.append(
                f"required_commands: `{wanted}` last exited {last.get('exit_code')}"
            )
        elif last.get("dirty") is not False:
            problems.append(f"required_commands: `{wanted}` ran on a dirty tree")
        elif head is None or not last.get("git_commit"):
            problems.append(f"required_commands: `{wanted}` evidence has no git commit")
        elif last["git_commit"] != head and not _only_state_changes(project, last["git_commit"], head):
            problems.append(
                f"required_commands: `{wanted}` evidence is for {str(last['git_commit'])[:12]}, "
                f"HEAD is {head[:12]}; rerun `jes run -- {wanted}`"
            )
    return problems


def live_problems(project: Path, commands: list[str]) -> list[str]:
    """Rerun each command now (``jes check --strict``). Nothing is recorded."""
    problems: list[str] = []
    for command in commands:
        argv = shlex.split(command)
        if not argv:
            problems.append("required_commands: empty command")
            continue
        code, _, err = execute(argv, project)
        if code != 0:
            tail = err.decode(errors="replace").strip().splitlines()[-1:]
            problems.append(
                f"required_commands: strict rerun of `{normalize_command(command)}` exited {code}"
                + (f" ({tail[0]})" if tail else "")
            )
    return problems
