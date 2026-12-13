"""Optional project policy: ``.jes/policy.json`` evaluated on the real git diff.

When the file is absent, ``jes check`` is unchanged. When present, every rule
is checked against ``git diff <base>...HEAD`` (committed changes only) and any
violation makes ``jes check`` exit 1.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

import jsonschema

POLICY_NAME = "policy.json"
SCHEMA_PATH = Path(__file__).resolve().with_name("policy.schema.json")
DEFAULT_BASES = ("origin/main", "main")
BASE_ENV = "JES_BASE"
FETCH_HINT = "in CI use actions/checkout with fetch-depth: 0 (or set JES_BASE / policy `base`)"


@dataclass(frozen=True)
class Change:
    path: str
    added: int
    deleted: int
    binary: bool = False


def policy_path(project: Path) -> Path:
    return project / ".jes" / POLICY_NAME


def glob_to_regex(glob: str) -> re.Pattern[str]:
    """``**`` crosses directories, ``*`` and ``?`` stay inside one segment."""
    out: list[str] = []
    i = 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def matches(glob: str, path: str) -> bool:
    return glob_to_regex(glob).match(path) is not None


def load_policy(path: Path) -> tuple[dict | None, list[str]]:
    """Parse and validate the policy file. Returns (policy, errors)."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, [f"policy is not JSON: {exc.msg}"]
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    found = sorted(e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(document))
    if found:
        return None, [f"policy schema: {item}" for item in found]
    return document, _regex_errors(document)


def _regex_errors(policy: dict) -> list[str]:
    errors: list[str] = []
    for rule in policy.get("forbidden_patterns", []):
        try:
            re.compile(rule["regex"])
        except re.error as exc:
            errors.append(f"policy forbidden_patterns: bad regex {rule['regex']!r}: {exc}")
    for command in required_commands(policy):
        try:
            if not shlex.split(command):
                errors.append("policy required_commands: empty command")
        except ValueError as exc:
            errors.append(f"policy required_commands: bad command {command!r}: {exc}")
    return errors


def required_commands(policy: dict) -> list[str]:
    return [
        item if isinstance(item, str) else item["command"]
        for item in policy.get("required_commands", [])
    ]


DIFF_RULES = ("frozen", "max_lines", "forbidden_patterns", "scope_globs")


def state_required(policy: dict) -> bool:
    return policy.get("require_state", True) is not False


def state_optional(project: Path) -> bool:
    """True when a valid policy sets ``require_state: false``."""
    path = policy_path(project)
    if not path.is_file():
        return False
    policy, errors = load_policy(path)
    return policy is not None and not errors and not state_required(policy)


def _commit_files(project: Path, base: str) -> tuple[list[tuple[str, set[str]]], str | None]:
    result = _git(project, "log", "--reverse", "--no-renames", "--name-only", "--format=%x00%H", f"{base}..HEAD")
    if result.returncode != 0:
        return [], f"require_state_before_code: git log failed: {result.stderr.decode().strip()}"
    commits: list[tuple[str, set[str]]] = []
    for chunk in result.stdout.decode("utf-8", errors="replace").split("\0"):
        lines = [ln for ln in chunk.splitlines() if ln]
        if lines:
            commits.append((lines[0], set(lines[1:])))
    return commits, None


def state_before_code_errors(project: Path, base: str, state_file: Path | None) -> list[str]:
    if state_file is None:
        return ["require_state_before_code: no state file path to inspect"]
    try:
        rel = state_file.resolve().relative_to(project.resolve()).as_posix()
    except ValueError:
        return [f"require_state_before_code: state file {state_file} is outside the project"]
    commits, error = _commit_files(project, base)
    if error:
        return [error]
    state_idx = next((i for i, (_, files) in enumerate(commits) if rel in files), None)
    code_idx = next(
        (i for i, (_, files) in enumerate(commits) if any(not f.startswith(".jes/") for f in files)),
        None,
    )
    if code_idx is None:
        return []
    if state_idx is None:
        return [f"require_state_before_code: no commit in the branch adds {rel}, but code was committed"]
    if code_idx < state_idx:
        return [
            f"require_state_before_code: code commit {commits[code_idx][0][:8]} precedes "
            f"the first commit of {rel} ({commits[state_idx][0][:8]})"
        ]
    return []


def _git(project: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=project, capture_output=True, check=False)


def _merge_base(project: Path, ref: str) -> str | None:
    result = _git(project, "merge-base", ref, "HEAD")
    sha = result.stdout.decode().strip()
    return sha if result.returncode == 0 and sha else None


def resolve_base(project: Path, configured: str | None) -> tuple[str | None, str | None]:
    """Return (merge-base sha, error). Order: JES_BASE, policy ``base``, origin/main, main."""
    explicit = os.environ.get(BASE_ENV, "").strip() or configured
    candidates = (explicit,) if explicit else DEFAULT_BASES
    for ref in candidates:
        sha = _merge_base(project, ref)
        if sha:
            return sha, None
    tried = ", ".join(candidates)
    return None, f"policy: cannot find a merge-base with HEAD (tried {tried}); {FETCH_HINT}"


def diff_changes(project: Path, base: str) -> tuple[list[Change], str | None]:
    result = _git(project, "diff", "--no-renames", "--numstat", "-z", f"{base}...HEAD")
    if result.returncode != 0:
        return [], f"policy: git diff failed: {result.stderr.decode().strip()}"
    changes: list[Change] = []
    for record in result.stdout.decode("utf-8", errors="replace").split("\0"):
        if not record:
            continue
        added, deleted, path = record.split("\t", 2)
        binary = added == "-"
        changes.append(Change(path, 0 if binary else int(added), 0 if binary else int(deleted), binary))
    return changes, None


def added_lines(project: Path, base: str, path: str) -> list[str]:
    result = _git(project, "diff", "--no-renames", "-U0", f"{base}...HEAD", "--", path)
    lines = result.stdout.decode("utf-8", errors="replace").splitlines()
    return [ln[1:] for ln in lines if ln.startswith("+") and not ln.startswith("+++")]


def line_count_at_head(project: Path, path: str) -> int | None:
    """Lines of ``path`` at HEAD, or None when the file does not exist there."""
    result = _git(project, "show", f"HEAD:{path}")
    if result.returncode != 0:
        return None
    data = result.stdout
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def frozen_errors(changes: list[Change], rules: list[dict]) -> list[str]:
    errors: list[str] = []
    for rule in rules:
        mode = rule.get("mode", "strict")
        for change in changes:
            if not matches(rule["glob"], change.path):
                continue
            if mode == "strict" or change.binary:
                errors.append(f"frozen: {change.path} changed (rule {rule['glob']!r}, strict)")
            elif change.added - change.deleted > 0:
                errors.append(
                    f"frozen: {change.path} grew by {change.added - change.deleted} lines "
                    f"(+{change.added}/-{change.deleted}; rule {rule['glob']!r}, delta_le_zero)"
                )
    return errors


def max_lines_errors(project: Path, changes: list[Change], rules: list[dict]) -> list[str]:
    errors: list[str] = []
    for rule in rules:
        for change in changes:
            if not matches(rule["glob"], change.path) or change.binary:
                continue
            count = line_count_at_head(project, change.path)
            if count is not None and count > rule["max"]:
                errors.append(
                    f"max_lines: {change.path} has {count} lines, limit {rule['max']} "
                    f"(rule {rule['glob']!r})"
                )
    return errors


def forbidden_errors(project: Path, base: str, changes: list[Change], rules: list[dict]) -> list[str]:
    errors: list[str] = []
    for rule in rules:
        pattern = re.compile(rule["regex"])
        for change in changes:
            if change.binary or not matches(rule["glob"], change.path):
                continue
            for line in added_lines(project, base, change.path):
                if pattern.search(line):
                    errors.append(f"forbidden_patterns: {change.path}: {rule['message']} (added: {line.strip()[:80]!r})")
    return errors


def scope_errors(changes: list[Change], globs: list[str]) -> list[str]:
    errors: list[str] = []
    for change in changes:
        if change.path.startswith(".jes/"):
            continue
        if not any(matches(glob, change.path) for glob in globs):
            errors.append(f"scope_globs: {change.path} is outside the allowed scope {globs}")
    return errors


def evaluate(project: Path, policy: dict, state_file: Path | None = None) -> list[str]:
    base, error = resolve_base(project, policy.get("base"))
    if error or base is None:
        return [error or "policy: no base"]
    changes, error = diff_changes(project, base)
    if error:
        return [error]
    errors = frozen_errors(changes, policy.get("frozen", []))
    errors += max_lines_errors(project, changes, policy.get("max_lines", []))
    errors += forbidden_errors(project, base, changes, policy.get("forbidden_patterns", []))
    if "scope_globs" in policy:
        errors += scope_errors(changes, policy["scope_globs"])
    if policy.get("require_state_before_code") is True:
        errors += state_before_code_errors(project, base, state_file)
    return errors


def policy_problems(project: Path, state_file: Path | None = None, strict: bool = False) -> list[str]:
    """Lines to print when the policy is bad or violated. Empty: no policy, or all rules hold."""
    path = policy_path(project)
    if not path.is_file():
        return []
    policy, errors = load_policy(path)
    if errors or policy is None:
        return errors
    commands = required_commands(policy)
    problems: list[str] = []
    if (
        not commands
        or any(key in policy for key in DIFF_RULES)
        or "base" in policy
        or policy.get("require_state_before_code") is True
    ):
        problems += evaluate(project, policy, state_file)
    if commands:
        from jes import evidence_log

        if strict:
            problems += evidence_log.live_problems(project, commands)
        elif state_file is None:
            problems.append("required_commands: no state file to read evidence from")
        else:
            problems += evidence_log.command_problems(project, state_file, commands)
    return problems
