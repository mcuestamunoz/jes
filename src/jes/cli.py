"""Command line for the optional package.

``jes check`` and ``jes state`` read the project from the current directory
unless ``--state`` or ``--root`` says otherwise. They do not use the location
of this file. No JES rule requires these commands.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from jes.check import check_path
from jes.evidence_log import cmd_run
from jes.gate import cmd_gate_clear, cmd_gate_list
from jes.hygiene import cmd_init, cmd_prune
from jes.state import (
    MODES,
    TRIGGER_TYPES,
    cmd_close,
    cmd_interpret,
    cmd_migrate,
    cmd_move,
    cmd_new,
    cmd_rename,
    cmd_show,
    cmd_validate,
    resolve_state_path,
)


def _add_pointer_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--wo", help="Work Order id recorded in the history index. Not file content.")
    parser.add_argument("--contract", help="Path of the phase contract, if known. Stored as a pointer.")
    parser.add_argument("--report", help="Path of the phase report, if known. Stored as a pointer.")
    parser.add_argument("--tests", help="Path of the phase tests, if known. Stored as a pointer.")


def _add_path_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--state",
        default=None,
        help=(
            "Path to the Engineering State JSON file. "
            "Default: .jes/state/<branch>.json under --root or the current directory."
        ),
    )
    parser.add_argument(
        "--root",
        default=None,
        help=(
            "Project directory for per-branch .jes/state/ files. "
            "Default: the current directory. --state still selects the state file when set."
        ),
    )
    parser.add_argument(
        "--branch",
        default=None,
        help=(
            "Git branch name for the default state file (before auto-detection). "
            "Same as the JES_BRANCH environment variable; the flag wins when both are set."
        ),
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jes",
        description="Optional JES commands. No JES rule requires them.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Check an Engineering State file")
    check.add_argument(
        "--strict",
        action="store_true",
        help="Also re-run the policy required_commands live and require them to pass (CI).",
    )
    _add_path_args(check)

    run = sub.add_parser(
        "run",
        help="Run a command and record mechanical evidence in the branch history",
    )
    _add_path_args(run)
    run.add_argument("argv", nargs=argparse.REMAINDER, help="-- <command> [args...]")

    gate = sub.add_parser("gate", help="List or clear authority_gates on the current branch")
    gate_sub = gate.add_subparsers(dest="gate_command", required=True)
    gate_list = gate_sub.add_parser("list", help="Show authority_gates for the current branch")
    _add_path_args(gate_list)
    gate_clear = gate_sub.add_parser("clear", help="Remove one authority gate with audit history")
    gate_clear.add_argument("gate", help="Exact gate string to remove")
    gate_clear.add_argument("--reason", required=True, help="Audit reason for clearing the gate")
    _add_path_args(gate_clear)

    init = sub.add_parser("init", help="Create .jes/ and .jes/.gitignore (idempotent)")
    init.add_argument("--root", default=None, help="Project directory. Default: the current directory.")
    init.add_argument("--with-policy", action="store_true", help="Also create a minimal .jes/policy.json if absent.")

    prune = sub.add_parser("prune", help="Archive or delete state files of branches that no longer exist")
    prune.add_argument("--root", default=None, help="Project directory. Default: the current directory.")
    mode = prune.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="List what would be pruned (default).")
    mode.add_argument("--apply", action="store_true", help="Move orphans to .jes/state/archive/.")
    prune.add_argument("--delete", action="store_true", help="With --apply: delete orphans instead of archiving.")

    state = sub.add_parser("state", help="Create, move, and read Engineering State")
    state_sub = state.add_subparsers(dest="state_command", required=True)

    new = state_sub.add_parser("new", help="Write an initial state file. --mode is required.")
    new.add_argument("--mode", required=True, choices=sorted(MODES))
    new.add_argument("--intent", help="Optional Cycle Intent. Without it the file stays idle.")
    new.add_argument("--scope")
    _add_pointer_args(new)
    _add_path_args(new)

    interpret = state_sub.add_parser(
        "interpret",
        help="Create or restore a cycle. --mode is required. No keyword heuristic.",
    )
    interpret.add_argument("--message", required=True)
    interpret.add_argument("--mode", required=True, choices=sorted(MODES))
    interpret.add_argument("--scope")
    interpret.add_argument(
        "--no-persist",
        action="store_true",
        help="Print the state without writing the file.",
    )
    _add_path_args(interpret)

    move = state_sub.add_parser("move", help="Move current_mode with a typed trigger")
    move.add_argument("--mode", required=True, choices=sorted(MODES))
    move.add_argument("--trigger", required=True, choices=sorted(TRIGGER_TYPES))
    move.add_argument(
        "--reason",
        "--note",
        dest="reason",
        help="Text stored in movement_trigger.reason. --note is a flag alias; the JSON field is reason.",
    )
    move.add_argument("--intent", help="Optional Cycle Intent update on movement")
    _add_pointer_args(move)
    _add_path_args(move)

    close = state_sub.add_parser("close", help="Close the branch cycle and archive its state files")
    close.add_argument("--reason", required=True, help="Why this cycle is closed")
    close.add_argument(
        "--into",
        default="main",
        help="Target branch that receives a history notification (default: main)",
    )
    _add_path_args(close)

    rename = state_sub.add_parser("rename", help="Rename per-branch state files when a git branch is renamed")
    rename.add_argument("old_branch", help="Previous git branch name")
    rename.add_argument("new_branch", help="New git branch name")
    _add_path_args(rename)

    show = state_sub.add_parser("show", help="Print the HUD and the state JSON")
    show.add_argument(
        "--history",
        action="store_true",
        help="List the append-only history index. Not the source of truth.",
    )
    show.add_argument("--wo", help="Show only history lines for this Work Order id.")
    _add_path_args(show)

    validate = state_sub.add_parser("validate", help="Same check as jes check")
    _add_path_args(validate)

    migrate = state_sub.add_parser(
        "migrate",
        help="Copy legacy engineering_state.json (+ history) into the current branch files.",
    )
    migrate.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing per-branch state or history file.",
    )
    _add_path_args(migrate)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "init":
        return cmd_init(args.root, with_policy=args.with_policy)
    if args.command == "prune":
        return cmd_prune(args.root, apply=args.apply, delete=args.delete)
    branch = getattr(args, "branch", None)
    path = resolve_state_path(getattr(args, "state", None), getattr(args, "root", None), branch)
    root = getattr(args, "root", None)
    if args.command == "check":
        return check_path(path, root=root, strict=args.strict)
    if args.command == "run":
        return cmd_run(args.argv, path, root=root)
    if args.command == "gate":
        if args.gate_command == "list":
            return cmd_gate_list(path, root=root)
        if args.gate_command == "clear":
            return cmd_gate_clear(path, args.gate, args.reason, root=root)
    if args.command == "state":
        if args.state_command == "new":
            return cmd_new(
                args.mode,
                path,
                intent=args.intent,
                scope=args.scope,
                root=args.root,
                wo=args.wo,
                contract=args.contract,
                report=args.report,
                tests=args.tests,
            )
        if args.state_command == "interpret":
            return cmd_interpret(
                args.message,
                args.mode,
                path,
                scope=args.scope,
                persist=not args.no_persist,
                root=root,
            )
        if args.state_command == "move":
            return cmd_move(
                path,
                args.mode,
                args.trigger,
                reason=args.reason,
                intent=args.intent,
                root=args.root,
                wo=args.wo,
                contract=args.contract,
                report=args.report,
                tests=args.tests,
            )
        if args.state_command == "close":
            return cmd_close(
                path,
                args.reason,
                into=args.into,
                root=root,
                branch=branch,
            )
        if args.state_command == "rename":
            return cmd_rename(args.old_branch, args.new_branch, root=root)
        if args.state_command == "show":
            return cmd_show(
                path,
                force_hud=True,
                history=args.history,
                wo=args.wo,
                root=args.root,
            )
        if args.state_command == "validate":
            return cmd_validate(path, root=root)
        if args.state_command == "migrate":
            return cmd_migrate(path, root=root, force=args.force)
    print("ERROR")
    print("- unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())