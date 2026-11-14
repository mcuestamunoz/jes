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