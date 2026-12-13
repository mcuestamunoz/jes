"""Repository hygiene commands: ``jes init`` and ``jes prune``."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from jes.branch import (
    LEGACY_STATE_NAME,
    archive_dir,
    branch_decode,
    is_git_work_tree,
    state_dir,
)

GITIGNORE_ENTRIES = ("artifacts/",)
POLICY_TEMPLATE = {"version": "1", "require_state": True}
HISTORY_SUFFIX = ".history.jsonl"
KEEP_BRANCHES = {"main", "default"}


def cmd_init(root: str | Path | None = None, with_policy: bool = False) -> int:
    project = Path(root) if root else Path.cwd()
    jes_dir = project / ".jes"
    jes_dir.mkdir(parents=True, exist_ok=True)

    gitignore = jes_dir / ".gitignore"
    existing = gitignore.read_text(encoding="utf-8").splitlines() if gitignore.is_file() else []
    missing = [entry for entry in GITIGNORE_ENTRIES if entry not in existing]
    if missing or not gitignore.is_file():
        lines = existing + missing
        gitignore.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"updated {gitignore.relative_to(project)}: ignoring {', '.join(missing)}")
    else:
        print(f"unchanged {gitignore.relative_to(project)}")

    if with_policy:
        policy = jes_dir / "policy.json"
        if policy.exists():
            print(f"unchanged {policy.relative_to(project)} (already exists)")
        else:
            policy.write_text(json.dumps(POLICY_TEMPLATE, indent=2) + "\n", encoding="utf-8")
            print(f"created {policy.relative_to(project)}")
    return 0


def _local_branches(project: Path) -> set[str] | None:
    """Local and origin-tracking branch names, without touching the network."""
    result = subprocess.run(
        ["git", "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes/origin"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    names: set[str] = set()
    for ref in result.stdout.splitlines():
        if ref.startswith("refs/heads/"):
            names.add(ref[len("refs/heads/"):])
        elif ref.startswith("refs/remotes/origin/"):
            names.add(ref[len("refs/remotes/origin/"):])
    return names


def orphan_files(project: Path, branches: set[str]) -> list[Path]:
    directory = state_dir(project)
    if not directory.is_dir():
        return []
    found: list[Path] = []
    for path in sorted(directory.iterdir()):
        if not path.is_file() or path.name == LEGACY_STATE_NAME:
            continue
        if path.name.endswith(HISTORY_SUFFIX):
            stem = path.name[: -len(HISTORY_SUFFIX)]
        elif path.suffix == ".json":
            stem = path.stem
        else:
            continue
        branch = branch_decode(stem)
        if branch in KEEP_BRANCHES or branch.startswith("detached-") or branch in branches:
            continue
        found.append(path)
    return found


def _unique(destination: Path) -> Path:
    if not destination.exists():
        return destination
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return destination.with_name(f"{stamp}.{destination.name}")


def cmd_prune(root: str | Path | None = None, apply: bool = False, delete: bool = False) -> int:
    project = Path(root) if root else Path.cwd()
    if delete and not apply:
        print("ERROR")
        print("- --delete requires --apply")
        return 2
    if not is_git_work_tree(project):
        print("ERROR")
        print("- jes prune needs a git work tree")
        return 2
    branches = _local_branches(project)
    if branches is None:
        print("ERROR")
        print("- cannot list git branches")
        return 2
    orphans = orphan_files(project, branches)
    if not orphans:
        print("nothing to prune")
        return 0
    action = "delete" if delete else "archive"
    for path in orphans:
        rel = path.relative_to(project)
        if not apply:
            print(f"would {action}: {rel}")
        elif delete:
            path.unlink()
            print(f"deleted: {rel}")
        else:
            archive_dir(project).mkdir(parents=True, exist_ok=True)
            destination = _unique(archive_dir(project) / path.name)
            shutil.move(str(path), str(destination))
            print(f"archived: {rel} -> {destination.relative_to(project)}")
    if not apply:
        print(f"dry run: {len(orphans)} file(s); rerun with --apply (and optionally --delete)")
    return 0
