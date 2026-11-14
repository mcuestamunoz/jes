"""Command line for the optional checker.

``jes check`` reads ``.jes/state/engineering_state.json`` in the current
directory unless ``--state`` points somewhere else. It does not search
upward and it does not use the location of this file.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from jes.check import check_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="jes",
        description="Optional JES checks. No JES rule requires this command.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="Check an Engineering State file")
    check.add_argument(
        "--state",
        default=".jes/state/engineering_state.json",
        help=(
            "Path to engineering_state.json. "
            "Default: .jes/state/engineering_state.json in the current directory."
        ),
    )
    args = parser.parse_args(argv)
    if args.command == "check":
        return check_path(Path(args.state))
    print("ERROR")
    print(f"- unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
