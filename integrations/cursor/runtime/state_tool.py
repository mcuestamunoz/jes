#!/usr/bin/env python3
"""JES-internal reference for this repository's scenarios.

Portable commands live in the ``jes`` package (``jes state``, ``jes check``).
They read the current directory. This file is not installed into other repos.

The keyword lists in ``looks_like_cycle_intent`` and ``infer_initial_mode``
exist only so ``validation/scenario_*.md`` can run without ``--mode``.
``STATE_PATH`` resolves per git branch for this repository (``parents[3]``).

``validate_state`` is ``jes.check.validate_state``. Move, save, and the HUD
call ``jes.state``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Checkout layout: the package is src/jes. An installed package is used as-is.
_SRC = Path(__file__).resolve().parents[3] / "src"
if (_SRC / "jes" / "check.py").is_file():
    _src_text = str(_SRC)
    if _src_text not in sys.path:
        sys.path.insert(0, _src_text)

from jes.check import SCHEMA_PATH, validate_state  # noqa: E402
from jes.state import (  # noqa: E402
    MODES,
    TRIGGER_TYPES,
    StateFileError,
    cmd_move as package_move,
    empty_state,
    initial_state,
    normalize_movement_trigger,
    read_state,
    render_hud,
    resolve_state_path,
    should_show_hud,
    write_state,
)
from jes.branch import exit_missing_state  # noqa: E402
from jes.check import check_path  # noqa: E402

# Jes-internal. Scenarios write this repository's state file, not the cwd.
ROOT = Path(__file__).resolve().parents[3]
STATE_PATH = resolve_state_path(root=str(ROOT))

EMPTY_NOTE = empty_state()


def load_state() -> dict:
    if not STATE_PATH.is_file():
        raise SystemExit(exit_missing_state(STATE_PATH))
    try:
        return read_state(STATE_PATH)
    except StateFileError as exc:
        print("ERROR")
        print(f"- {exc.message}")
        raise SystemExit(2) from exc


def save_state(state: dict) -> None:
    write_state(state, STATE_PATH)


def is_live(state: dict) -> bool:
    return state.get("execution_status") not in {None, "idle", "closed", "cancelled"} and bool(
        state.get("cycle_intent")
    )


def looks_like_cycle_intent(text: str) -> bool:
    """Jes-internal keyword heuristic for the scenario scripts. Not in the package."""
    t = text.strip().lower()
    if len(t) < 12:
        return False
    casual = {
        "hi",
        "hello",
        "hey",
        "thanks",
        "thank you",
        "ok",
        "okay",
        "hola",
        "buenas",
    }
    if t in casual:
        return False
    signals = [
        "explain",
        "analyze",
        "compare",
        "implement",
        "design",
        "review",
        "refactor",
        "document",
        "investigate",
        "research",
        "how does",
        "how do",
        "find where",
        "map",
        "propose",
        "validate",
    ]
    return any(s in t for s in signals)


def infer_initial_mode(cycle_intent: str) -> str:
    """Jes-internal substring heuristic. ``explanation`` contains ``plan``.

    The package does not call this. Pass ``--mode`` to ``jes state interpret``.
    """
    t = cycle_intent.strip().lower()
    if any(k in t for k in ("review", "validate", "check")):
        return "Validate"
    if t.startswith("implement") or any(
        k in t for k in ("execute the plan", "apply the plan", "execute plan", "apply plan")
    ):
        return "Build"
    if any(k in t for k in ("plan", "break down", "tasks", "execution plan")):
        return "Plan"
    if any(k in t for k in ("implement", "fix", "add ", "create code")):
        return "Build"
    if any(k in t for k in ("analyze", "analysis", "constraints", "risks", "mental model")):
        return "Model"
    if any(k in t for k in ("compare", "propose", "design", "alternative")):
        return "Design"
    if any(k in t for k in ("model", "entities", "domain")):
        return "Model"
    return "Explore"


def create_state(cycle_intent: str, scope: str | None, mode: str | None) -> dict:
    chosen_mode = mode or infer_initial_mode(cycle_intent)
    return initial_state(cycle_intent, scope, chosen_mode)


def cmd_interpret(args: argparse.Namespace) -> int:
    """Scenario interpreter. Uses the keyword lists above, then the package writer."""
    message = args.message.strip()
    if not looks_like_cycle_intent(message):
        print("NO_CYCLE")
        print("reason: message does not qualify as Cycle Intent")
        return 0

    existing = load_state()
    if is_live(existing) and existing.get("cycle_intent"):
        if existing["cycle_intent"].strip().lower() == message.lower():
            print("RESTORE")
            print(render_hud(existing) if should_show_hud(existing, force=True) else "hud: hidden")
            print(json.dumps(existing, indent=2, ensure_ascii=False))
            return 0
        print("CONFLICT")
        print("reason: live cycle exists with different cycle_intent")
        print(render_hud(existing))
        return 2

    state = create_state(message, args.scope, args.mode)
    errors = validate_state(state)
    if errors:
        print("INVALID")
        for e in errors:
            print(f"- {e}")
        return 1

    if args.persist:
        save_state(state)
        print("CREATE_PERSISTED")
    else:
        print("CREATE_SESSION")
    if should_show_hud(state) or args.hud:
        print(render_hud(state))
    else:
        print("hud: hidden")
    print(json.dumps(state, indent=2, ensure_ascii=False))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    state = load_state()
    if args.hud or should_show_hud(state):
        print(render_hud(state))
    print(json.dumps(state, indent=2, ensure_ascii=False))
    return 0


def cmd_persist(args: argparse.Namespace) -> int:
    if args.file:
        state = json.loads(Path(args.file).read_text(encoding="utf-8"))
    else:
        state = json.loads(sys.stdin.read())
    state = normalize_movement_trigger(state)
    errors = validate_state(state)
    if errors:
        print("INVALID")
        for e in errors:
            print(f"- {e}")
        return 1
    save_state(state)
    print(f"PERSISTED {STATE_PATH}")
    return 0


def cmd_clear(args: argparse.Namespace) -> int:
    state = empty_state()
    if args.status in {"closed", "cancelled", "idle"}:
        state["execution_status"] = args.status
    if args.status == "closed":
        state["coherence_checklist"] = [
            "code",
            "tests",
            "docs",
            "contracts",
            "workflow",
        ]
    save_state(state)
    print(f"CLEARED -> {state['execution_status']}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    path = Path(args.file) if args.file else STATE_PATH
    return check_path(path)


def cmd_hud(args: argparse.Namespace) -> int:
    print(render_hud(load_state()))
    return 0


def cmd_move(args: argparse.Namespace) -> int:
    return package_move(
        STATE_PATH,
        args.mode,
        args.trigger,
        reason=args.reason,
        intent=args.intent,
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Jes-internal scenario runner. Portable commands are `jes state`."
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("interpret", help="Scenario interpreter with the English keyword heuristic")
    i.add_argument("--message", required=True)
    i.add_argument("--scope")
    i.add_argument("--mode")
    i.add_argument("--persist", action="store_true")
    i.add_argument("--hud", action="store_true")
    i.set_defaults(func=cmd_interpret)

    s = sub.add_parser("show", help="Show persisted state")
    s.add_argument("--hud", action="store_true")
    s.set_defaults(func=cmd_show)

    pr = sub.add_parser("persist", help="Persist state JSON from stdin or --file")
    pr.add_argument("--file")
    pr.set_defaults(func=cmd_persist)

    c = sub.add_parser("clear", help="Clear live state")
    c.add_argument("--status", default="idle", choices=["idle", "closed", "cancelled"])
    c.set_defaults(func=cmd_clear)

    v = sub.add_parser("validate", help="Same check as jes check, on this repo's state file by default")
    v.add_argument("--file")
    v.set_defaults(func=cmd_validate)

    h = sub.add_parser("hud", help="Render Engineering HUD")
    h.set_defaults(func=cmd_hud)

    m = sub.add_parser("move", help="Lifecycle mode movement with typed trigger")
    m.add_argument("--mode", required=True, choices=sorted(MODES))
    m.add_argument("--trigger", required=True, choices=sorted(TRIGGER_TYPES))
    m.add_argument(
        "--reason",
        "--note",
        dest="reason",
        help="Text stored in movement_trigger.reason. --note is a flag alias; the JSON field is reason.",
    )
    m.add_argument("--intent", help="Optional Cycle Intent update on movement")
    m.set_defaults(func=cmd_move)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
