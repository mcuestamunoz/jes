"""Git branch detection and safe filesystem names for per-branch state."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from urllib.parse import quote, unquote

# Legacy single-file layout (v1.4.0 and earlier).
LEGACY_STATE_NAME = "engineering_state.json"
LEGACY_HISTORY_NAME = "history.jsonl"

MISSING_STATE_HINT = (
    "run `jes state new --mode <Mode>` or `jes state migrate` "
    "if upgrading from engineering_state.json"
)


def exit_missing_state(path: Path) -> int:
    """Print a standard missing-file error. Commands exit 2."""
    print("ERROR")
    print(f"- state file not found: {path}")
    print(f"- {MISSING_STATE_HINT}")
    return 2


def branch_encode(branch: str) -> str:
    """Map a git branch name to a collision-free, reversible filename stem.

    Uses URL quoting so ``cursor/foo`` becomes ``cursor%2Ffoo`` and unusual
    characters stay safe on all platforms.
    """
    return quote(branch, safe="")


def branch_decode(encoded: str) -> str:
    return unquote(encoded)


ARCHIVE_DIR_NAME = "archive"


def state_dir(root: Path) -> Path:
    return root / ".jes" / "state"


def archive_dir(root: Path) -> Path:
    return state_dir(root) / ARCHIVE_DIR_NAME


def branch_exists_in_git(root: Path, branch: str) -> bool:
    """True when ``branch`` names a local or remote-tracking ref in ``root``.

    Returns False outside a git work tree or when git is unavailable.
    """
    cwd = os.fspath(root)
    try:
        inside = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        return False
    local = subprocess.run(
        ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if local.returncode == 0:
        return True
    remote = subprocess.run(
        ["git", "show-ref", "--verify", "--quiet", f"refs/remotes/origin/{branch}"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if remote.returncode == 0:
        return True
    listed = subprocess.run(
        ["git", "branch", "-a", "--list", branch, f"remotes/origin/{branch}"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode == 0 and listed.stdout.strip():
        return True
    ls_remote = subprocess.run(
        ["git", "ls-remote", "--heads", "origin", branch],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if ls_remote.returncode == 0 and ls_remote.stdout.strip():
        return True
    return False


def is_git_work_tree(root: Path) -> bool:
    try:
        inside = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=os.fspath(root),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return inside.returncode == 0 and inside.stdout.strip() == "true"


def live_state_json_files(root: Path) -> list[Path]:
    """Per-branch ``*.json`` files directly under ``.jes/state/``, not archive or legacy."""
    directory = state_dir(root)
    if not directory.is_dir():
        return []
    out: list[Path] = []
    for path in sorted(directory.glob("*.json")):
        if path.name == LEGACY_STATE_NAME:
            continue
        out.append(path)
    return out


def detect_branch(root: os.PathLike[str] | str, override: str | None = None) -> str:
    """Current branch key for state paths.

    Precedence: ``override`` (CLI ``--branch``), then ``JES_BRANCH``, then git.
    Outside a git repo: ``default``. Detached HEAD: ``detached-<short-sha>``.
    """
    if override:
        return override
    env = os.environ.get("JES_BRANCH", "").strip()
    if env:
        return env
    cwd = os.fspath(root)
    try:
        inside = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return "default"
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        return "default"
    try:
        current = subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return "default"
    if current.returncode == 0 and current.stdout.strip():
        return current.stdout.strip()
    try:
        short = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return "detached"
    if short.returncode == 0 and short.stdout.strip():
        return f"detached-{short.stdout.strip()}"
    return "detached"