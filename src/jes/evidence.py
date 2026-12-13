"""Optional evidence manifest for ``jes check``.

``.jes/evidence.json`` is a project file. When it is absent, check behaves
as before. When it is present, each matching file is compared with the commit
that last changed the branch state file. A newer proof does not change the
mode. Check exits 1 and prints the confirmation command.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from jes.branch import branch_decode
from jes.state import MODES

MANIFEST_NAME = "evidence.json"


def manifest_path(project: Path) -> Path:
    return project / ".jes" / MANIFEST_NAME


def evidence_problems(project: Path, state_file: Path) -> list[str]:
    """Lines to print when the manifest is bad or a proof is newer than state.

    An empty list means the check does not fail for evidence. ``main`` is
    skipped: its state file is not the working cycle.
    """
    path = manifest_path(project)
    if not path.is_file():
        return []
    branch = branch_decode(state_file.stem)
    if branch == "main":
        return []
    rules, errors = _load_rules(path)
    if errors:
        return errors
    stale = _stale(project, state_file, rules)
    if not stale:
        return []
    winner = max(stale, key=lambda item: (item[0], item[1]))
    _, _, proof, mode = winner
    reason = proof.relative_to(project).as_posix()
    return [
        f"evidence {reason} is newer than {state_file.name}",
        f"suggested mode: {mode}",
        (
            "confirm: jes state move --mode "
            f"{mode} --trigger evidence --reason \"{reason}\""
        ),
    ]


def _load_rules(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [], [f"evidence manifest is not JSON: {exc.msg}"]
    if not isinstance(document, dict) or not isinstance(document.get("rules"), list):
        return [], ["evidence manifest must be an object with a rules list"]
    rules: list[dict[str, str]] = []
    for index, rule in enumerate(document["rules"]):
        if not isinstance(rule, dict):
            return [], [f"evidence rule {index} must be an object"]
        glob = rule.get("glob")
        mode = rule.get("mode")
        if not isinstance(glob, str) or not glob:
            return [], [f"evidence rule {index} needs a glob string"]
        if mode not in MODES:
            return [], [f"evidence rule {index} has unknown mode {mode!r}"]
        rules.append({"glob": glob, "mode": mode})
    return rules, []


def _stale(
    project: Path, state_file: Path, rules: list[dict[str, str]]
) -> list[tuple[str, int, Path, str]]:
    state_commit = _last_commit(project, state_file)
    found: list[tuple[str, int, Path, str]] = []
    for index, rule in enumerate(rules):
        for proof in sorted(project.glob(rule["glob"])):
            if not proof.is_file():
                continue
            if _is_dirty(project, proof) or state_commit is None:
                found.append(("9999-12-31T00:00:00Z", index, proof, rule["mode"]))
                continue
            proof_commit = _last_commit(project, proof)
            if proof_commit is None:
                found.append(("9999-12-31T00:00:00Z", index, proof, rule["mode"]))
                continue
            if _is_ancestor(project, proof_commit, state_commit):
                continue
            found.append((_commit_time(project, proof_commit), index, proof, rule["mode"]))
    return found


def _git(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )


def _last_commit(project: Path, path: Path) -> str | None:
    try:
        relative = path.resolve().relative_to(project.resolve()).as_posix()
    except ValueError:
        return None
    result = _git(project, "log", "-1", "--format=%H", "--", relative)
    commit = result.stdout.strip()
    if result.returncode != 0 or not commit:
        return None
    return commit


def _commit_time(project: Path, commit: str) -> str:
    result = _git(project, "show", "-s", "--format=%cI", commit)
    return result.stdout.strip() or commit


def _is_ancestor(project: Path, ancestor: str, descendant: str) -> bool:
    result = _git(project, "merge-base", "--is-ancestor", ancestor, descendant)
    return result.returncode == 0


def _is_dirty(project: Path, path: Path) -> bool:
    try:
        relative = path.resolve().relative_to(project.resolve()).as_posix()
    except ValueError:
        return False
    result = _git(project, "status", "--porcelain", "--", relative)
    return bool(result.stdout.strip())
